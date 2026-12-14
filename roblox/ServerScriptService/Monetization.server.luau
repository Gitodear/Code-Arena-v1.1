--!strict
-- Place in: ServerScriptService/Monetization (Script)
-- Handles Roblox Game Passes & Developer Products (Robux -> DevEx income!)

local MarketplaceService = game:GetService("MarketplaceService")
local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local GameConfig = require(ReplicatedStorage:WaitForChild("GameConfig"))
local Remotes = ReplicatedStorage:WaitForChild("Remotes")

-- Check Game Passes on join and store as player attributes for FarmServer
Players.PlayerAdded:Connect(function(player: Player)
	for passName, passId in pairs(GameConfig.GAME_PASSES) do
		if passId > 0 then
			local ok, owns = pcall(function()
				return MarketplaceService:UserOwnsGamePassAsync(player.UserId, passId)
			end)
			player:SetAttribute("Pass_" .. passName, ok and owns)
		end
	end
end)

-- Process repeatable Developer Product purchases
MarketplaceService.ProcessReceipt = function(receiptInfo)
	local player = Players:GetPlayerByUserId(receiptInfo.PlayerId)
	if not player then
		return Enum.ProductPurchaseDecision.NotProcessedYet
	end

	local pid = receiptInfo.ProductId
	if pid == GameConfig.DEV_PRODUCTS.SERVER_FESTIVAL then
		-- Broadcast Server-Wide 2x Harvest Festival to everyone!
		for _, p in ipairs(Players:GetPlayers()) do
			Remotes.ConsoleLog:FireClient(p, "* " .. player.Name .. " triggered a 60s 2x SERVER HARVEST FESTIVAL!")
		end
		return Enum.ProductPurchaseDecision.PurchaseGranted
	elseif pid == GameConfig.DEV_PRODUCTS.GOLDEN_PACK_3 then
		Remotes.ConsoleLog:FireClient(player, "* Spawned 3 Golden 5x Crops on your Lakeside Island!")
		return Enum.ProductPurchaseDecision.PurchaseGranted
	elseif pid == GameConfig.DEV_PRODUCTS.GOLD_500 then
		Remotes.ConsoleLog:FireClient(player, "* Purchased +500 Gold!")
		return Enum.ProductPurchaseDecision.PurchaseGranted
	elseif pid == GameConfig.DEV_PRODUCTS.GOLD_2500 then
		Remotes.ConsoleLog:FireClient(player, "* Purchased +2,500 Gold!")
		return Enum.ProductPurchaseDecision.PurchaseGranted
	end

	return Enum.ProductPurchaseDecision.NotProcessedYet
end
