# Code Arena — Roblox Studio Setup, Launch & Hype Guide

All ready-to-use Luau scripts for **Code Arena (Roblox Edition)** are in this `roblox/` folder.

## 1. Drop Into Roblox Studio (5 Minutes)
1. Open **Roblox Studio** → create a new **Baseplate** place (delete the default `Baseplate` part in `Workspace`).
2. Copy each script into its matching Roblox Studio service:
   - `ReplicatedStorage/GameConfig.luau` → **ModuleScript** named `GameConfig` inside `ReplicatedStorage`
   - `ReplicatedStorage/BotInterpreter.luau` → **ModuleScript** named `BotInterpreter` inside `ReplicatedStorage`
   - `ServerScriptService/WorldBuilder.server.luau` → **Script** named `WorldBuilder` inside `ServerScriptService`
   - `ServerScriptService/FarmServer.server.luau` → **Script** named `FarmServer` inside `ServerScriptService`
   - `ServerScriptService/Monetization.server.luau` → **Script** named `Monetization` inside `ServerScriptService`
   - `StarterPlayerScripts/IntroDemo.client.luau` → **LocalScript** named `IntroDemo` inside `StarterPlayer/StarterPlayerScripts`
   - `StarterPlayerScripts/CodeStudioUI.client.luau` → **LocalScript** named `CodeStudioUI` inside `StarterPlayer/StarterPlayerScripts`
3. **Upload Your 10 Vegetable Sprites:** Open **Asset Manager → Images → Bulk Import** and select `assets/sprites/crops/*.png`, then paste each `rbxassetid://...` into `GameConfig.CROPS`.
4. **Enable DataStores:** `Game Settings → Security → Enable Studio Access to API Services = ON`.
5. Press **Play (F5)** in Roblox Studio — the 3D Alpine Lake, Mountains, Farmhouse, 6 Lakeside Farm Islands, Intro Demo, and safe Code Studio will spawn automatically!

## 2. Monetization & Publishing Checklist
1. Publish via `File → Publish to Roblox` (set to **Public** when ready).
2. In **Creator Dashboard → Monetization**, create your **Game Passes** (`OVERCLOCK_2X`, `EXTRA_DRONE`, `VIP_LAKESIDE`) and **Developer Products** (`SERVER_FESTIVAL`, `GOLDEN_PACK_3`, `GOLD_500`, `GOLD_2500`), then paste their numeric IDs into `GameConfig.luau`.
3. Complete the **Experience Questionnaire** (Age Guidelines), upload a 512×512 Icon & 3–5 Thumbnails, and enable **Private Servers**.
4. **DevEx Income:** Once you reach **30,000 Earned Robux** (from Game Passes, Dev Products, and Roblox Premium Payouts), cash out via **Creator Dashboard → DevEx** (13+, verified ID, Tipalti account).
