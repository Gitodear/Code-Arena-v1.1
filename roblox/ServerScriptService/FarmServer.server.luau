--!strict
-- Place in: ServerScriptService/FarmServer (Script)
-- Server-authoritative farm state, DataStore persistence, 5 Weathers,
-- Shared Server Tasks, Market Booms, and 100% code-driven Bot execution!

local Players = game:GetService("Players")
local Lighting = game:GetService("Lighting")
local DataStoreService = game:GetService("DataStoreService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")
local Workspace = game:GetService("Workspace")

local GameConfig = require(ReplicatedStorage:WaitForChild("GameConfig"))
local BotInterpreter = require(ReplicatedStorage:WaitForChild("BotInterpreter"))
local Remotes = ReplicatedStorage:WaitForChild("Remotes")

local store = DataStoreService:GetDataStore("CodeArena_v1")

local currentWeather = "sunny"
local hotCrop = "garlic"
local serverTask = { Id = 1, Crop = "garlic", Progress = 0, Target = 60, Reward = 150 }
local festivalEnd = 0

type PlayerFarm = {
	Slot: Model,
	Gold: number,
	FarmLevel: number,
	SpeedLevel: number,
	Harvested: number,
	OrdersDone: number,
	UnlockedCrops: { [string]: boolean },
	UnlockedUpgrades: { [string]: boolean },
	Tiles: { [string]: { Crop: string?, Growth: number, Water: number, Fertility: number, Golden: boolean } },
	BotX: number,
	BotY: number,
	RunToken: number,
	SeenDemo: boolean,
}

local farms: { [Player]: PlayerFarm } = {}

local function tileKey(x: number, y: number): string
	return x .. "," .. y
end

local function rebuildPlots(farm: PlayerFarm)
	local plots = farm.Slot:FindFirstChild("Plots")
	if not plots then return end
	plots:ClearAllChildren()

	local size = GameConfig.FARM_SIZES[farm.FarmLevel]
	local origin: Vector3 = farm.Slot:GetAttribute("Origin")
	local step = 4.2
	local half = (size - 1) * step * 0.5

	for y = 0, size - 1 do
		for x = 0, size - 1 do
			local key = tileKey(x, y)
			if not farm.Tiles[key] then
				farm.Tiles[key] = { Crop = "garlic", Growth = 1.0, Water = 0.0, Fertility = 1.0, Golden = false }
			end
			local p = Instance.new("Part")
			p.Name = "Tile_" .. x .. "_" .. y
			p.Anchored = true
			p.Size = Vector3.new(3.8, 0.5, 3.8)
			p.Position = origin + Vector3.new(x * step - half, 3.25, y * step - half)
			p.Color = Color3.fromRGB(122, 86, 52)
			p.Material = Enum.Material.Ground
			p.Parent = plots
		end
	end
end

local function syncPlayer(player: Player)
	local farm = farms[player]
	if not farm then return end
	Remotes.SyncState:FireClient(player, {
		Gold = farm.Gold,
		FarmSize = GameConfig.FARM_SIZES[farm.FarmLevel],
		TickRate = GameConfig.SPEED_TIERS[farm.SpeedLevel],
		Harvested = farm.Harvested,
		Weather = currentWeather,
		HotCrop = hotCrop,
		ServerTask = serverTask,
		Festival = math.max(0, festivalEnd - os.clock()),
		UnlockedCrops = farm.UnlockedCrops,
		UnlockedUpgrades = farm.UnlockedUpgrades,
		SeenDemo = farm.SeenDemo,
	})
end

local function makeBotAPI(player: Player, farm: PlayerFarm, token: number)
	local function tickWait()
		local rate = GameConfig.SPEED_TIERS[farm.SpeedLevel]
		task.wait(1 / math.max(1, rate))
	end
	local function updateBotVisual()
		local bot = farm.Slot:FindFirstChild("FarmerBot") :: BasePart?
		local size = GameConfig.FARM_SIZES[farm.FarmLevel]
		local origin: Vector3 = farm.Slot:GetAttribute("Origin")
		local step = 4.2
		local half = (size - 1) * step * 0.5
		if bot then
			bot.Position = origin + Vector3.new(farm.BotX * step - half, 5.2, farm.BotY * step - half)
		end
	end

	return {
		move = function(dx: number, dy: number)
			local size = GameConfig.FARM_SIZES[farm.FarmLevel]
			farm.BotX = math.clamp(farm.BotX + math.clamp(math.floor(dx or 0), -1, 1), 0, size - 1)
			farm.BotY = math.clamp(farm.BotY + math.clamp(math.floor(dy or 0), -1, 1), 0, size - 1)
			updateBotVisual()
			tickWait()
		end,
		get_world_size = function()
			return GameConfig.FARM_SIZES[farm.FarmLevel]
		end,
		get_weather = function()
			return currentWeather
		end,
		get_hot_crop = function()
			return hotCrop
		end,
		get_gold = function()
			return farm.Gold
		end,
		can_harvest = function()
			local t = farm.Tiles[tileKey(farm.BotX, farm.BotY)]
			return t ~= nil and t.Crop ~= nil and (t.Growth >= 1.0 or t.Golden)
		end,
		can_plant = function()
			local t = farm.Tiles[tileKey(farm.BotX, farm.BotY)]
			return t ~= nil and t.Crop == nil
		end,
		harvest = function()
			local t = farm.Tiles[tileKey(farm.BotX, farm.BotY)]
			if t and t.Crop and (t.Growth >= 1.0 or t.Golden) then
				local spec = GameConfig.CROPS[t.Crop]
				local mult = t.Fertility * (if t.Crop == hotCrop then 2.2 else 1.0) * (if t.Golden then 5.0 else 1.0)
				if os.clock() < festivalEnd then mult *= 2.0 end
				local earned = math.max(1, math.floor(spec.BaseGold * mult + 0.5))
				farm.Gold += earned
				farm.Harvested += 1
				if t.Crop == serverTask.Crop then
					serverTask.Progress += 1
					if serverTask.Progress >= serverTask.Target then
						festivalEnd = os.clock() + 60
						for p, f in pairs(farms) do
							f.Gold += serverTask.Reward
							Remotes.ConsoleLog:FireClient(p, "* SERVER TASK COMPLETE! +2x Harvest Festival for 60s!")
						end
						serverTask = { Id = serverTask.Id + 1, Crop = GameConfig.CROP_ORDER[math.random(1, 3)], Progress = 0, Target = serverTask.Target + 25, Reward = serverTask.Reward + 60 }
					end
				end
				t.Crop = nil
				t.Growth = 0
				t.Golden = false
				syncPlayer(player)
			end
			tickWait()
		end,
		plant = function(cropId: string?)
			local t = farm.Tiles[tileKey(farm.BotX, farm.BotY)]
			local cid = cropId or hotCrop
			if not farm.UnlockedCrops[cid] then cid = "garlic" end
			if t and t.Crop == nil then
				t.Crop = cid
				t.Growth = 0.05
			end
			tickWait()
		end,
		water = function()
			if not farm.UnlockedUpgrades["irrigation"] then
				error("Unlock Irrigation in the Shop to use api.water()!")
			end
			local t = farm.Tiles[tileKey(farm.BotX, farm.BotY)]
			if t then t.Water = 1.0 end
			tickWait()
		end,
	}
end

-- Assign Lakeside Island on Player Join & load DataStore
Players.PlayerAdded:Connect(function(player: Player)
	local slots = Workspace:WaitForChild("FarmSlots"):GetChildren()
	local chosen: Model? = nil
	for _, s in ipairs(slots) do
		if s:GetAttribute("OwnerUserId") == 0 then
			s:SetAttribute("OwnerUserId", player.UserId)
			chosen = s :: Model
			break
		end
	end
	if not chosen then return end

	local saved: any = nil
	pcall(function()
		saved = store:GetAsync("u_" .. player.UserId)
	end)

	local farm: PlayerFarm = {
		Slot = chosen,
		Gold = if saved then (saved.Gold or 0) else 0,
		FarmLevel = if saved then (saved.FarmLevel or 1) else 1,
		SpeedLevel = if saved then (saved.SpeedLevel or 1) else 1,
		Harvested = if saved then (saved.Harvested or 0) else 0,
		OrdersDone = if saved then (saved.OrdersDone or 0) else 0,
		UnlockedCrops = if saved and saved.UnlockedCrops then saved.UnlockedCrops else { garlic = true },
		UnlockedUpgrades = if saved and saved.UnlockedUpgrades then saved.UnlockedUpgrades else {},
		Tiles = {},
		BotX = 0,
		BotY = 0,
		RunToken = 0,
		SeenDemo = if saved then (saved.SeenDemo == true) else false,
	}
	farms[player] = farm
	rebuildPlots(farm)
	syncPlayer(player)
end)

Players.PlayerRemoving:Connect(function(player: Player)
	local farm = farms[player]
	if farm then
		farm.RunToken += 1
		farm.Slot:SetAttribute("OwnerUserId", 0)
		pcall(function()
			store:SetAsync("u_" .. player.UserId, {
				Gold = farm.Gold,
				FarmLevel = farm.FarmLevel,
				SpeedLevel = farm.SpeedLevel,
				Harvested = farm.Harvested,
				OrdersDone = farm.OrdersDone,
				UnlockedCrops = farm.UnlockedCrops,
				UnlockedUpgrades = farm.UnlockedUpgrades,
				SeenDemo = true,
			})
		end)
		farms[player] = nil
	end
end)

Remotes.SubmitCode.OnServerEvent:Connect(function(player: Player, code: string)
	local farm = farms[player]
	if not farm or type(code) ~= "string" or #code > 8000 then return end
	farm.RunToken += 1
	local myToken = farm.RunToken
	task.spawn(function()
		BotInterpreter.Run(
			code,
			makeBotAPI(player, farm, myToken),
			function() return farm.RunToken ~= myToken end,
			function(msg) Remotes.ConsoleLog:FireClient(player, msg) end
		)
	end)
end)

Remotes.StopCode.OnServerEvent:Connect(function(player: Player)
	local farm = farms[player]
	if farm then farm.RunToken += 1 end
end)

Remotes.UnlockSeed.OnServerEvent:Connect(function(player: Player, cropId: string)
	local farm = farms[player]
	local spec = GameConfig.CROPS[cropId]
	if not farm or not spec or farm.UnlockedCrops[cropId] then return end
	if farm.Gold >= spec.UnlockCost then
		farm.Gold -= spec.UnlockCost
		farm.UnlockedCrops[cropId] = true
		Remotes.ConsoleLog:FireClient(player, "* Unlocked " .. spec.Label .. " seeds!")
		syncPlayer(player)
	end
end)

-- 5-Weather & Crop Growth World Loop
task.spawn(function()
	local weatherList = { "sunny", "rain", "dusk", "heatwave", "storm" }
	local wTimer = 38
	local mTimer = 40
	while true do
		task.wait(0.5)
		wTimer -= 0.5
		mTimer -= 0.5

		if wTimer <= 0 then
			wTimer = 42
			currentWeather = weatherList[math.random(1, #weatherList)]
			Lighting.ClockTime = if currentWeather == "dusk" then 18.2 elseif currentWeather == "storm" then 20.5 else 13.5
		end
		if mTimer <= 0 then
			mTimer = 40
			hotCrop = GameConfig.CROP_ORDER[math.random(1, #GameConfig.CROP_ORDER)]
		end

		local wCfg = GameConfig.WEATHERS[currentWeather]
		for player, farm in pairs(farms) do
			for _, t in pairs(farm.Tiles) do
				if wCfg.AutoWater then
					t.Water = 1.0
				elseif t.Water > 0 then
					t.Water = math.max(0, t.Water - (0.5 * wCfg.WaterEvap) / 18.0)
				end
				if t.Crop and t.Growth < 1.0 then
					local spec = GameConfig.CROPS[t.Crop]
					local mult = wCfg.GrowthMult * (if t.Water > 0.05 then 2.5 else 1.0)
					t.Growth = math.min(1.0, t.Growth + (0.5 * mult) / spec.GrowTime)
				end
			end
			syncPlayer(player)
		end
	end
end)
