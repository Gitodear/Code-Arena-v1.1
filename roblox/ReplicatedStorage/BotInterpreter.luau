--!strict
-- Place in: ReplicatedStorage/BotInterpreter (ModuleScript)
-- Safe, sandboxed Python-style bot script runner for Roblox (zero loadstring risk!)
-- Supports: while True:, for i in range(n):, if/elif/else, variables, and api.* commands.

local BotInterpreter = {}

type Context = {
	vars: { [string]: any },
	api: { [string]: (...any) -> any },
	shouldStop: () -> boolean,
	onPrint: (string) -> (),
	steps: number,
}

local function trim(s: string): string
	return (s:gsub("^%s+", ""):gsub("%s+$", ""))
end

local function getIndent(line: string): number
	local spaces = line:match("^( *)") or ""
	return #spaces
end

local function evalExpr(expr: string, ctx: Context): any
	expr = trim(expr)
	if expr == "True" or expr == "true" then return true end
	if expr == "False" or expr == "false" then return false end
	if expr == "None" or expr == "nil" then return nil end

	local num = tonumber(expr)
	if num ~= nil then return num end

	local strMatch = expr:match('^"(.*)"$') or expr:match("^'(.*)'$")
	if strMatch ~= nil then return strMatch end

	-- Negation: not X
	local notInner = expr:match("^not%s+(.+)$")
	if notInner then
		return not evalExpr(notInner, ctx)
	end

	-- Comparisons: ==, !=, >=, <=, >, <
	for _, op in ipairs({ "==", "!=", ">=", "<=", ">", "<" }) do
		local lhs, rhs = expr:match("^(.-)%s*" .. op .. "%s*(.+)$")
		if lhs and rhs then
			local a, b = evalExpr(lhs, ctx), evalExpr(rhs, ctx)
			if op == "==" then return a == b
			elseif op == "!=" then return a ~= b
			elseif op == ">=" then return (tonumber(a) or 0) >= (tonumber(b) or 0)
			elseif op == "<=" then return (tonumber(a) or 0) <= (tonumber(b) or 0)
			elseif op == ">"  then return (tonumber(a) or 0) >  (tonumber(b) or 0)
			elseif op == "<"  then return (tonumber(a) or 0) <  (tonumber(b) or 0)
			end
		end
	end

	-- Simple arithmetic: +, -
	local aStr, aOp, bStr = expr:match("^([%w_%.%(%)%s]+)%s*([%+%-])%s*([%w_%.%(%)%s]+)$")
	if aStr and aOp and bStr and trim(aStr) ~= "" then
		local av, bv = tonumber(evalExpr(aStr, ctx)) or 0, tonumber(evalExpr(bStr, ctx)) or 0
		return if aOp == "+" then av + bv else av - bv
	end

	-- API call: api.method(args)
	local method, argStr = expr:match("^api%.([%w_]+)%((.*)%)$")
	if method then
		local fn = ctx.api[method]
		if not fn then
			error("Unknown api command: api." .. method .. "()")
		end
		local args = {}
		if trim(argStr) ~= "" then
			for part in argStr:gmatch("[^,]+") do
				table.insert(args, evalExpr(part, ctx))
			end
		end
		return fn(table.unpack(args))
	end

	-- print(...)
	local printArgs = expr:match("^print%((.*)%)$")
	if printArgs then
		local parts = {}
		for part in printArgs:gmatch("[^,]+") do
			table.insert(parts, tostring(evalExpr(part, ctx)))
		end
		ctx.onPrint(table.concat(parts, " "))
		return nil
	end

	-- Unary minus variable: -direction
	local negVar = expr:match("^%-([%w_]+)$")
	if negVar then
		return -(tonumber(ctx.vars[negVar]) or 0)
	end

	return ctx.vars[expr]
end

local function parseLines(code: string): { { indent: number, text: string, lineno: number } }
	local out = {}
	local n = 0
	for raw in (code .. "\n"):gmatch("(.-)\n") do
		n += 1
		local clean = raw:gsub("\t", "    "):gsub("#.*$", "")
		if trim(clean) ~= "" then
			table.insert(out, { indent = getIndent(clean), text = trim(clean), lineno = n })
		end
	end
	return out
end

local function collectBlock(lines, startIdx: number, parentIndent: number): ({ any }, number)
	local block = {}
	local i = startIdx
	while i <= #lines and lines[i].indent > parentIndent do
		table.insert(block, lines[i])
		i += 1
	end
	return block, i
end

local function execBlock(lines, ctx: Context)
	local i = 1
	while i <= #lines do
		if ctx.shouldStop() then return end
		ctx.steps += 1
		if ctx.steps % 200 == 0 then
			task.wait() -- prevent server lag on tight loops
		end

		local line = lines[i]
		local txt = line.text

		-- while <cond>:
		local wCond = txt:match("^while%s+(.+):$")
		if wCond then
			local body, nextI = collectBlock(lines, i + 1, line.indent)
			while not ctx.shouldStop() and evalExpr(wCond, ctx) do
				execBlock(body, ctx)
			end
			i = nextI
			continue
		end

		-- for <var> in range(<expr>):
		local fVar, fRange = txt:match("^for%s+([%w_]+)%s+in%s+range%((.+)%):$")
		if fVar and fRange then
			local body, nextI = collectBlock(lines, i + 1, line.indent)
			local limit = math.clamp(tonumber(evalExpr(fRange, ctx)) or 0, 0, 500)
			for k = 0, limit - 1 do
				if ctx.shouldStop() then break end
				ctx.vars[fVar] = k
				execBlock(body, ctx)
			end
			i = nextI
			continue
		end

		-- if <cond>: (with optional else:)
		local ifCond = txt:match("^if%s+(.+):$")
		if ifCond then
			local ifBody, nextI = collectBlock(lines, i + 1, line.indent)
			local elseBody = nil
			if nextI <= #lines and lines[nextI].indent == line.indent and lines[nextI].text == "else:" then
				elseBody, nextI = collectBlock(lines, nextI + 1, line.indent)
			end
			if evalExpr(ifCond, ctx) then
				execBlock(ifBody, ctx)
			elseif elseBody then
				execBlock(elseBody, ctx)
			end
			i = nextI
			continue
		end

		-- Assignment: var = expr
		local varName, rhs = txt:match("^([%w_]+)%s*=%s*(.+)$")
		if varName and rhs and not txt:find("==") then
			ctx.vars[varName] = evalExpr(rhs, ctx)
		else
			evalExpr(txt, ctx)
		end
		i += 1
	end
end

function BotInterpreter.Run(code: string, apiTable: { [string]: (...any) -> any }, shouldStop: () -> boolean, onPrint: (string) -> ())
	local parsed = parseLines(code)
	local ctx: Context = {
		vars = {},
		api = apiTable,
		shouldStop = shouldStop,
		onPrint = onPrint,
		steps = 0,
	}
	local ok, err = pcall(function()
		execBlock(parsed, ctx)
	end)
	if not ok then
		onPrint("! Error: " .. tostring(err))
	else
		onPrint("> Script finished.")
	end
end

return BotInterpreter
