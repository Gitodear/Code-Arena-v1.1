--!strict
-- Place in: ReplicatedStorage/GameConfig (ModuleScript)
-- Master configuration for Code Arena (Roblox Edition): 10 Vegetables, 5 Weathers, Tech Tree & Monetization

local GameConfig = {}

GameConfig.FARM_SIZES = { 4, 5, 6, 7, 8, 10, 12 }
GameConfig.FARM_EXPAND_COSTS = { 60, 180, 420, 850, 1800, 3800 }

GameConfig.SPEED_TIERS = { 6, 10, 16, 24, 36, 55 }
GameConfig.SPEED_COSTS = { 35, 95, 220, 480, 950 }

GameConfig.WEATHERS = {
	sunny = { Label = "Sunny", GrowthMult = 1.0, WaterEvap = 1.0, AutoWater = false, GoldenMult = 1.0 },
	rain = { Label = "Rainstorm", GrowthMult = 1.15, WaterEvap = 0.0, AutoWater = true, GoldenMult = 1.0 },
	dusk = { Label = "Golden Dusk", GrowthMult = 1.0, WaterEvap = 0.8, AutoWater = false, GoldenMult = 2.0 },
	heatwave = { Label = "Heatwave", GrowthMult = 0.6, WaterEvap = 2.5, AutoWater = false, GoldenMult = 1.0 },
	storm = { Label = "Thunderstorm", GrowthMult = 1.2, WaterEvap = 0.0, AutoWater = true, GoldenMult = 1.5 },
}

-- Replace ImageId with your uploaded rbxassetid:// from Roblox Studio Asset Manager
GameConfig.CROPS = {
	garlic   = { Tier = 1, Label = "Garlic",   GrowTime = 3.0,  BaseGold = 6,   UnlockCost = 0,    Trait = "booster", Milestone = "Starter",                     Color = Color3.fromRGB(230, 224, 206), ImageId = "" },
	scallion = { Tier = 1, Label = "Scallion", GrowTime = 4.0,  BaseGold = 10,  UnlockCost = 20,   Trait = "row",     Milestone = "Harvest 5 Garlic",            Color = Color3.fromRGB(124, 196, 102), ImageId = "" },
	onion    = { Tier = 2, Label = "Onion",    GrowTime = 5.2,  BaseGold = 16,  UnlockCost = 65,   Trait = "booster", Milestone = "Complete Order #1",           Color = Color3.fromRGB(186, 86, 128),  ImageId = "" },
	cabbage  = { Tier = 2, Label = "Cabbage",  GrowTime = 6.2,  BaseGold = 24,  UnlockCost = 110,  Trait = "rich",    Milestone = "Expand Island to 5x5",        Color = Color3.fromRGB(122, 194, 88),  ImageId = "" },
	cucumber = { Tier = 3, Label = "Cucumber", GrowTime = 7.2,  BaseGold = 36,  UnlockCost = 190,  Trait = "thirsty", Milestone = "Irrigation + Water 10 tiles", Color = Color3.fromRGB(64, 168, 92),   ImageId = "" },
	tomato   = { Tier = 3, Label = "Tomato",   GrowTime = 8.2,  BaseGold = 50,  UnlockCost = 280,  Trait = "thirsty", Milestone = "Complete 3 Market Orders",    Color = Color3.fromRGB(220, 74, 58),   ImageId = "" },
	potato   = { Tier = 4, Label = "Potato",   GrowTime = 9.0,  BaseGold = 68,  UnlockCost = 440,  Trait = "rich",    Milestone = "Island 6x6 + 40 harvests",    Color = Color3.fromRGB(188, 146, 92),  ImageId = "" },
	corn     = { Tier = 4, Label = "Corn",     GrowTime = 10.2, BaseGold = 95,  UnlockCost = 620,  Trait = "row",     Milestone = "Reach 350 Gold/min GPM",      Color = Color3.fromRGB(242, 198, 62),  ImageId = "" },
	chili    = { Tier = 5, Label = "Chili",    GrowTime = 11.0, BaseGold = 130, UnlockCost = 920,  Trait = "thirsty", Milestone = "6 Orders + 1 Heatwave",       Color = Color3.fromRGB(232, 54, 48),   ImageId = "" },
	eggplant = { Tier = 5, Label = "Eggplant", GrowTime = 12.5, BaseGold = 185, UnlockCost = 1450, Trait = "rich",    Milestone = "8x8 + Silver Sprint Medal",   Color = Color3.fromRGB(142, 78, 182),  ImageId = "" },
}

GameConfig.CROP_ORDER = {
	"garlic", "scallion", "onion", "cabbage", "cucumber",
	"tomato", "potato", "corn", "chili", "eggplant",
}

GameConfig.UPGRADES = {
	scarecrow   = { Title = "Scarecrow Sentinel", Cost = 110, Category = "land" },
	drone_1     = { Title = "Helper Drone Mk.I",  Cost = 240, Category = "land" },
	drone_2     = { Title = "Helper Drone Mk.II", Cost = 680, Category = "land" },
	compost     = { Title = "Rich Compost",       Cost = 125, Category = "seeds" },
	golden_luck = { Title = "Golden Seed Luck",   Cost = 290, Category = "seeds" },
	smart_sense = { Title = "Smart Sensors",      Cost = 55,  Category = "code" },
	irrigation  = { Title = "Irrigation Logic",   Cost = 90,  Category = "code" },
	auto_nav    = { Title = "Auto-Pathfinding",   Cost = 160, Category = "code" },
	area_tools  = { Title = "3x3 Batch Commands", Cost = 340, Category = "code" },
}

-- Replace these 0s with your real Roblox Creator Dashboard Game Pass & Dev Product IDs
GameConfig.GAME_PASSES = {
	OVERCLOCK_2X = 0, -- 149 Robux: 2x Bot Clock Speed
	EXTRA_DRONE  = 0, -- 249 Robux: +1 Autonomous Helper Drone
	VIP_LAKESIDE = 0, -- 399 Robux: 2x Order Rewards + Golden Hat + VIP Biome
}

GameConfig.DEV_PRODUCTS = {
	SERVER_FESTIVAL = 0, -- 49 Robux: 60s 2x Harvest Festival for ENTIRE server!
	GOLDEN_PACK_3   = 0, -- 35 Robux: Spawns 3 Golden Crops on your island
	GOLD_500        = 0, -- 29 Robux: +500 Gold
	GOLD_2500       = 0, -- 99 Robux: +2,500 Gold
}

return GameConfig
