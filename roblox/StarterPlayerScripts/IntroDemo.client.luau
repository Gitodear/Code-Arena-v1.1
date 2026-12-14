--!strict
-- Place in: StarterPlayer/StarterPlayerScripts/IntroDemo (LocalScript)
-- Plays the first-time 3D Alpine Lake -> Mountains -> Farmhouse -> Island cinematic demo,
-- then hands full code-only control to the player!

local Players = game:GetService("Players")
local TweenService = game:GetService("TweenService")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local player = Players.LocalPlayer
local camera = workspace.CurrentCamera
local Remotes = ReplicatedStorage:WaitForChild("Remotes")

local skipped = false

local function playIntroDemo()
	local gui = Instance.new("ScreenGui")
	gui.Name = "IntroDemoGui"
	gui.ResetOnSpawn = false
	gui.Parent = player:WaitForChild("PlayerGui")

	local banner = Instance.new("TextLabel")
	banner.Size = UDim2.new(0.7, 0, 0, 62)
	banner.Position = UDim2.new(0.15, 0, 0.85, 0)
	banner.BackgroundColor3 = Color3.fromRGB(16, 22, 32)
	banner.BackgroundTransparency = 0.12
	banner.TextColor3 = Color3.fromRGB(255, 232, 140)
	banner.Font = Enum.Font.GothamBold
	banner.TextSize = 20
	banner.Text = "1/3  Welcome to Alpine Lake! Your 3D Farm Island, Farmhouse & Mountain Valley await."
	banner.Parent = gui

	local skipBtn = Instance.new("TextButton")
	skipBtn.Size = UDim2.new(0, 140, 0, 40)
	skipBtn.Position = UDim2.new(1, -160, 1, -60)
	skipBtn.BackgroundColor3 = Color3.fromRGB(56, 78, 112)
	skipBtn.TextColor3 = Color3.new(1, 1, 1)
	skipBtn.Font = Enum.Font.GothamBold
	skipBtn.TextSize = 15
	skipBtn.Text = "Skip Demo ->"
	skipBtn.Parent = gui

	skipBtn.MouseButton1Click:Connect(function()
		skipped = true
	end)

	camera.CameraType = Enum.CameraType.Scriptable

	local shots = {
		{
			From = CFrame.new(0, 95, 240) * CFrame.Angles(math.rad(-20), 0, 0),
			To   = CFrame.new(120, 65, 160) * CFrame.Angles(math.rad(-22), math.rad(35), 0),
			Time = 5.0,
			Text = "1/3  Welcome to Alpine Lake! Explore the Mountains, Lake & Farmhouse.",
		},
		{
			From = CFrame.new(120, 65, 160) * CFrame.Angles(math.rad(-22), math.rad(35), 0),
			To   = CFrame.new(0, 32, 48) * CFrame.Angles(math.rad(-26), 0, 0),
			Time = 5.5,
			Text = "2/3  100% CODE-DRIVEN: Write Python-style code to farm, react to 5 Weathers & complete Server Tasks!",
		},
		{
			From = CFrame.new(0, 32, 48) * CFrame.Angles(math.rad(-26), 0, 0),
			To   = CFrame.new(105, 42, 35) * CFrame.Angles(math.rad(-35), math.rad(75), 0),
			Time = 4.5,
			Text = "3/3  It's all yours now! Open the Code Studio and press RUN!",
		},
	}

	for _, shot in ipairs(shots) do
		if skipped then break end
		banner.Text = shot.Text
		camera.CFrame = shot.From
		local tw = TweenService:Create(camera, TweenInfo.new(shot.Time, Enum.EasingStyle.Sine, Enum.EasingDirection.InOut), { CFrame = shot.To })
		tw:Play()
		local elapsed = 0
		while elapsed < shot.Time and not skipped do
			elapsed += task.wait(0.1)
		end
		tw:Cancel()
	end

	camera.CameraType = Enum.CameraType.Custom
	gui:Destroy()
end

-- Play automatically for first-time players once state syncs
local started = false
Remotes.SyncState.OnClientEvent:Connect(function(state)
	if not started then
		started = true
		if not state.SeenDemo then
			task.spawn(playIntroDemo)
		end
	end
end)
