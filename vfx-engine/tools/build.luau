-- Packs src/ into VFXEngine.rbxl (demo place) and VFXEngine.rbxm (just the module).
--   lune run tools/build.luau
local fs = require("@lune/fs")
local roblox = require("@lune/roblox")

local function script(class, name, file)
	local s = roblox.Instance.new(class)
	s.Name = name
	s.Source = fs.readFile(file)
	return s
end

local function engine()
	local root = script("ModuleScript", "VFXEngine", "src/VFXEngine/init.luau")
	for _, n in { "Canvas", "Util" } do
		script("ModuleScript", n, `src/VFXEngine/{n}.luau`).Parent = root
	end
	local effects = roblox.Instance.new("Folder")
	effects.Name = "Effects"
	effects.Parent = root
	for _, f in fs.readDir("src/VFXEngine/Effects") do
		script("ModuleScript", (f:gsub("%.luau$", "")), "src/VFXEngine/Effects/" .. f).Parent = effects
	end
	return root
end

fs.writeFile("VFXEngine.rbxm", roblox.serializeModel({ engine() }))

local game = roblox.Instance.new("DataModel")
engine().Parent = game:GetService("ReplicatedStorage")
local demo = script("LocalScript", "Demo", "src/Demo/init.client.luau")
script("ModuleScript", "Stages", "src/Demo/Stages.luau").Parent = demo
local scripts = roblox.Instance.new("StarterPlayerScripts")
scripts.Parent = game:GetService("StarterPlayer")
demo.Parent = scripts
game:GetService("Players").CharacterAutoLoads = false
game:GetService("Workspace")
game:GetService("Lighting")
fs.writeFile("VFXEngine.rbxl", roblox.serializePlace(game))

local check = roblox.deserializePlace(fs.readFile("VFXEngine.rbxl"))
for _, d in check:GetDescendants() do
	if d:IsA("LuaSourceContainer") then
		print(d:GetFullName(), #d.Source)
	end
end
