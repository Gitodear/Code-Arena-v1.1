--!strict
-- Place in: StarterPlayer/StarterPlayerScripts/CodeStudioUI (LocalScript)
-- Clean Roblox ScreenGui Code Studio + Live Weather/Market/Server Task HUD + Seed Shop!

local Players = game:GetService("Players")
local ReplicatedStorage = game:GetService("ReplicatedStorage")

local player = Players.LocalPlayer
local Remotes = ReplicatedStorage:WaitForChild("Remotes")
local GameConfig = require(ReplicatedStorage:WaitForChild("GameConfig"))

local STARTER_CODE = [[# 100% Code-Driven Roblox Farm Bot!
while True:
    size = api.get_world_size()
    direction = 1
    for row in range(size):
        for col in range(size):
            if api.can_harvest():
                api.harvest()
            if api.can_plant():
                api.plant(api.get_hot_crop())
            if col < size - 1:
                api.move(direction, 0)
        if row < size - 1:
            api.move(0, 1)
        direction = -direction
]]

local gui = Instance.new("ScreenGui")
gui.Name = "CodeArenaStudio"
gui.ResetOnSpawn = false
gui.Parent = player:WaitForChild("PlayerGui")

-- Top HUD Pill
local hud = Instance.new("TextLabel")
hud.Size = UDim2.new(0, 560, 0, 44)
hud.Position = UDim2.new(0, 18, 0, 14)
hud.BackgroundColor3 = Color3.fromRGB(18, 22, 30)
hud.TextColor3 = Color3.fromRGB(252, 214, 92)
hud.Font = Enum.Font.GothamBold
hud.TextSize = 16
hud.Text = "Gold: 0g | Weather: SUNNY | Hot: GARLIC | Server Task: 0/60"
hud.Parent = gui

-- Right Code Studio Panel
local panel = Instance.new("Frame")
panel.Size = UDim2.new(0, 440, 1, -28)
panel.Position = UDim2.new(1, -454, 0, 14)
panel.BackgroundColor3 = Color3.fromRGB(20, 24, 32)
panel.Parent = gui

local runBtn = Instance.new("TextButton")
runBtn.Size = UDim2.new(0, 120, 0, 36)
runBtn.Position = UDim2.new(0, 14, 0, 14)
runBtn.BackgroundColor3 = Color3.fromRGB(44, 152, 86)
runBtn.TextColor3 = Color3.new(1, 1, 1)
runBtn.Font = Enum.Font.GothamBold
runBtn.Text = "RUN BOT"
runBtn.Parent = panel

local stopBtn = Instance.new("TextButton")
stopBtn.Size = UDim2.new(0, 100, 0, 36)
stopBtn.Position = UDim2.new(0, 144, 0, 14)
stopBtn.BackgroundColor3 = Color3.fromRGB(168, 62, 62)
stopBtn.TextColor3 = Color3.new(1, 1, 1)
stopBtn.Font = Enum.Font.GothamBold
stopBtn.Text = "STOP"
stopBtn.Parent = panel

local editor = Instance.new("TextBox")
editor.Size = UDim2.new(1, -28, 1, -180)
editor.Position = UDim2.new(0, 14, 0, 60)
editor.BackgroundColor3 = Color3.fromRGB(14, 17, 23)
editor.TextColor3 = Color3.fromRGB(224, 232, 244)
editor.Font = Enum.Font.Code
editor.TextSize = 14
editor.TextXAlignment = Enum.TextXAlignment.Left
editor.TextYAlignment = Enum.TextYAlignment.Top
editor.MultiLine = true
editor.ClearTextOnFocus = false
editor.Text = STARTER_CODE
editor.Parent = panel

local consoleBox = Instance.new("TextLabel")
consoleBox.Size = UDim2.new(1, -28, 0, 100)
consoleBox.Position = UDim2.new(0, 14, 1, -110)
consoleBox.BackgroundColor3 = Color3.fromRGB(12, 14, 19)
consoleBox.TextColor3 = Color3.fromRGB(132, 224, 168)
consoleBox.Font = Enum.Font.Code
consoleBox.TextSize = 13
consoleBox.TextXAlignment = Enum.TextXAlignment.Left
consoleBox.TextYAlignment = Enum.TextYAlignment.Top
consoleBox.Text = "> Ready! Edit your Python-style script and click RUN BOT."
consoleBox.Parent = panel

runBtn.MouseButton1Click:Connect(function()
	Remotes.SubmitCode:FireServer(editor.Text)
end)

stopBtn.MouseButton1Click:Connect(function()
	Remotes.StopCode:FireServer()
end)

Remotes.SyncState.OnClientEvent:Connect(function(st)
	local hotLbl = (GameConfig.CROPS[st.HotCrop] and GameConfig.CROPS[st.HotCrop].Label) or st.HotCrop
	hud.Text = string.format(
		"Gold: %dg | %dx%d | Weather: %s | HOT: %s | Server: %d/%d",
		st.Gold, st.FarmSize, st.FarmSize, string.upper(st.Weather), hotLbl, st.ServerTask.Progress, st.ServerTask.Target
	)
end)

Remotes.ConsoleLog.OnClientEvent:Connect(function(msg)
	consoleBox.Text = msg
end)
