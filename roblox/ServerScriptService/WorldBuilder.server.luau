--!strict
-- Place in: ServerScriptService/WorldBuilder (Script)
-- Procedurally generates the 3D Alpine Lake, Mountain Range, Pine Trees,
-- Central Server Task Board, and 6 Lakeside Player Farm Islands with Farmhouses!

local Workspace = game:GetService("Workspace")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local envFolder = Instance.new("Folder")
envFolder.Name = "AlpineValley"
envFolder.Parent = Workspace

local slotsFolder = Instance.new("Folder")
slotsFolder.Name = "FarmSlots"
slotsFolder.Parent = Workspace

local function makePart(props: { [string]: any }, parent: Instance): Part
	local p = Instance.new("Part")
	p.Anchored = true
	p.TopSurface = Enum.SurfaceType.Smooth
	p.BottomSurface = Enum.SurfaceType.Smooth
	for k, v in pairs(props) do
		(p :: any)[k] = v
	end
	p.Parent = parent
	return p
end

-- 1. Sparkling Alpine Lake
makePart({
	Name = "AlpineLake",
	Size = Vector3.new(900, 4, 900),
	Position = Vector3.new(0, -2, 0),
	Color = Color3.fromRGB(42, 118, 168),
	Material = Enum.Material.Glass,
	Transparency = 0.18,
}, envFolder)

-- Deep lakebed underneath
makePart({
	Name = "LakeBed",
	Size = Vector3.new(950, 2, 950),
	Position = Vector3.new(0, -10, 0),
	Color = Color3.fromRGB(22, 46, 68),
	Material = Enum.Material.Slate,
}, envFolder)

-- 2. Scenic 3D Mountain Range Ring around the horizon
local mountainCount = 18
for i = 1, mountainCount do
	local angle = (i / mountainCount) * math.pi * 2
	local radius = 320 + (i % 3) * 35
	local height = 95 + (i * 29) % 85
	local width = 90 + (i * 17) % 45
	local x = math.cos(angle) * radius
	local z = math.sin(angle) * radius

	local peak = Instance.new("WedgePart")
	peak.Name = "Mountain_" .. i
	peak.Anchored = true
	peak.Size = Vector3.new(width, height, width)
	peak.CFrame = CFrame.new(x, height / 2 - 4, z) * CFrame.Angles(0, angle + math.pi / 4, 0)
	peak.Color = Color3.fromRGB(68, 78, 92)
	peak.Material = Enum.Material.Rock
	peak.Parent = envFolder

	-- Snow cap near summit
	makePart({
		Name = "SnowCap_" .. i,
		Size = Vector3.new(width * 0.36, height * 0.22, width * 0.36),
		CFrame = CFrame.new(x, height - 10, z) * CFrame.Angles(0, angle, 0),
		Color = Color3.fromRGB(238, 244, 250),
		Material = Enum.Material.Snow,
	}, envFolder)
end

-- 3. Central Lake Server Task Board (visible from every island!)
local hubBase = makePart({
	Name = "CentralHubIsland",
	Shape = Enum.PartType.Cylinder,
	Size = Vector3.new(8, 36, 36),
	CFrame = CFrame.new(0, 2, 0) * CFrame.Angles(0, 0, math.rad(90)),
	Color = Color3.fromRGB(118, 162, 74),
	Material = Enum.Material.Grass,
}, envFolder)

local boardPart = makePart({
	Name = "ServerTaskBoard",
	Size = Vector3.new(24, 12, 1.5),
	Position = Vector3.new(0, 14, 0),
	Color = Color3.fromRGB(26, 32, 44),
	Material = Enum.Material.SmoothPlastic,
}, envFolder)

local sgui = Instance.new("SurfaceGui")
sgui.Name = "TaskGui"
sgui.Face = Enum.NormalId.Front
sgui.Parent = boardPart

local taskLabel = Instance.new("TextLabel")
taskLabel.Name = "TaskText"
taskLabel.Size = UDim2.fromScale(1, 1)
taskLabel.BackgroundTransparency = 1
taskLabel.TextColor3 = Color3.fromRGB(255, 224, 102)
taskLabel.TextScaled = true
taskLabel.Font = Enum.Font.GothamBold
taskLabel.Text = "SERVER TASK #1\nHarvest 60 Garlic -> 2x Festival!"
taskLabel.Parent = sgui

-- 4. Build 6 Lakeside Player Farm Islands around the Lake
local function buildFarmhouse(origin: Vector3, parent: Instance)
	local house = Instance.new("Model")
	house.Name = "Farmhouse"
	house.Parent = parent

	makePart({
		Name = "Walls",
		Size = Vector3.new(14, 10, 12),
		Position = origin + Vector3.new(-18, 6, -18),
		Color = Color3.fromRGB(228, 212, 184),
		Material = Enum.Material.WoodPlanks,
	}, house)

	makePart({
		Name = "Roof",
		Size = Vector3.new(16, 4, 14),
		Position = origin + Vector3.new(-18, 13, -18),
		Color = Color3.fromRGB(162, 62, 48),
		Material = Enum.Material.Slate,
	}, house)

	makePart({
		Name = "Window",
		Size = Vector3.new(3, 3, 0.5),
		Position = origin + Vector3.new(-18, 7, -11.9),
		Color = Color3.fromRGB(255, 224, 118),
		Material = Enum.Material.Neon,
	}, house)
end

local slotRadius = 115
for idx = 1, 6 do
	local angle = (idx / 6) * math.pi * 2
	local center = Vector3.new(math.cos(angle) * slotRadius, 0, math.sin(angle) * slotRadius)

	local slot = Instance.new("Model")
	slot.Name = "Slot" .. idx
	slot:SetAttribute("OwnerUserId", 0)
	slot:SetAttribute("Origin", center)
	slot.Parent = slotsFolder

	-- Grassy floating lakeside island + cliff base
	makePart({
		Name = "IslandGrass",
		Size = Vector3.new(64, 4, 64),
		Position = center + Vector3.new(0, 1, 0),
		Color = Color3.fromRGB(122, 166, 72),
		Material = Enum.Material.Grass,
	}, slot)

	makePart({
		Name = "IslandCliff",
		Size = Vector3.new(60, 10, 60),
		Position = center + Vector3.new(0, -5, 0),
		Color = Color3.fromRGB(74, 62, 54),
		Material = Enum.Material.Rock,
	}, slot)

	-- Wooden Lakeside Pier facing the center lake
	local toCenter = (Vector3.new(0, 0, 0) - center).Unit
	makePart({
		Name = "Pier",
		Size = Vector3.new(8, 1, 20),
		CFrame = CFrame.lookAt(center + toCenter * 38 + Vector3.new(0, 1.5, 0), Vector3.new(0, 1.5, 0)),
		Color = Color3.fromRGB(142, 102, 64),
		Material = Enum.Material.WoodPlanks,
	}, slot)

	buildFarmhouse(center, slot)

	-- Farmer Bot Rig (moved exclusively by player code!)
	local bot = makePart({
		Name = "FarmerBot",
		Size = Vector3.new(2.5, 4, 2.5),
		Position = center + Vector3.new(-9, 5, -9),
		Color = Color3.fromRGB(238, 192, 118),
		Material = Enum.Material.SmoothPlastic,
	}, slot)
	makePart({
		Name = "StrawHat",
		Size = Vector3.new(3.6, 0.8, 3.6),
		Position = bot.Position + Vector3.new(0, 2.3, 0),
		Color = Color3.fromRGB(224, 178, 72),
		Material = Enum.Material.Fabric,
	}, bot)

	local plots = Instance.new("Folder")
	plots.Name = "Plots"
	plots.Parent = slot
end

-- Create Remotes folder for client-server communication
local remotes = Instance.new("Folder")
remotes.Name = "Remotes"
remotes.Parent = ReplicatedStorage

for _, name in ipairs({ "SubmitCode", "StopCode", "BuyUpgrade", "UnlockSeed", "SyncState", "ConsoleLog" }) do
	local re = Instance.new("RemoteEvent")
	re.Name = name
	re.Parent = remotes
end

print("[CodeArena] 3D Alpine Valley, Lake, Mountains & 6 Farm Islands generated!")
