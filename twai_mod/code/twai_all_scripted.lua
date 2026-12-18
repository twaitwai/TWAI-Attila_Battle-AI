

function get_events()
	if _G.events then
		return _G.events;
	else
		local events = require "data.lua_scripts.events";
		_G.events = events;
		return events;
	end;
end;

--[[
Import all the lua scripts
--]]


local triggers = require "data.lua_scripts.export_triggers"
local ancillaries  = require "data.lua_scripts.export_ancillaries"
local historic_characters = require "data.lua_scripts.export_historic_characters"
local encyclopedia = require "data.lua_scripts.export_encyclopedia"
local experience = require "data.lua_scripts.export_experience"

events = get_events();


-- TWAI (PACK2): loads the TWAI entry point; everything above is the unchanged game file.
pcall(require, "data.lua_scripts.twai_boot")
