-- Run from a pinned Liturgical Companion checkout (see docs/corpus.md).
-- Only resolve readings. Neither the Office nor patristic commentaries enter this dataset.
if not setfenv then
    function setfenv(fn, env)
        assert(debug.setupvalue(fn, 1, env) == "_ENV")
    end
end
package.loaded["litcomp.roman1970.office"] = { new = function() return {select=function() end} end }
package.loaded["litcomp.roman1970.catena"] = { new = function() return {for_mass=function() end} end }
local source = require("litcomp.core.source").new(".")
local registry = source:get("source/registry")
local Date = require("litcomp.core.date")
local Roman = require("litcomp.roman1970").new(source)
local Request = require("litcomp.request")
print("date\tseason\tsunday\tweekday\tservice_id\tservice\tcelebration\tcommon\tposition\tslot\tform\tcitation\tpatch")
for dn = Date.parse("2023-12-03"), Date.parse("2029-12-02") - 1 do
    local day = Date.iso(dn)
    local req = assert(Request.normalize(registry, {date=day, calendar="MX"}))
    local e = Roman:entry(req)
    local ctx = Roman:context(req.calendar)
    if e.celebrations[1].rank == "rank.memorial" then
        local temporal = require("litcomp.roman1970.temporal")
        local key = temporal.lectionary_key(dn,ctx.transfers)
        local daily = ctx.lectionary:lookup("temporal",key,"day",dn)
        if daily and not e.masses[1].weekday_readings then
            e.masses[1].kind="mass.memorial"
            table.insert(e.masses,{kind="mass.day",celebration=key,readings=daily})
        end
    end
    if e.celebrations[1].id == "good-friday" then
        e.masses = {{kind="rite.passion", celebration="good-friday",
                     readings=assert(ctx.lectionary:lookup("temporal","good-friday","day",dn))}}
    end
    assert(#e.masses > 0,day)
    for i,m in ipairs(e.masses) do
        assert(m.readings,day .. " " .. m.kind)
        local readings, slots = {}, {}
        for _,r in ipairs(m.readings) do
            table.insert(readings,r)
            slots[r.slot:gsub("^slot%.","")]=true
        end
        local function fill(index,slot,cite,source_id)
            local forms=assert(require("litcomp.core.citation").parse(cite))
            table.insert(readings,index,{slot=slot,forms=forms,patch=source_id})
        end
        if m.kind=="mass.day" then
            local key=require("litcomp.roman1970.temporal").lectionary_key(dn,ctx.transfers)
            if not slots.first_reading and key=="palm-sunday" then
                fill(1,"first_reading","ISA 50:4-7","GR-palm")
            elseif not slots.first_reading and key=="ordinary-time-33-saturday" and e.cycles.weekday=="II" then
                fill(1,"first_reading","REV 11:4-12","Ambo-20261121")
            elseif not slots.psalm and key=="ordinary-time-4-monday" and e.cycles.weekday=="I" then
                fill(2,"psalm","PSA 31:20-24","USCCB-020325")
            elseif not slots.psalm and key=="ordinary-time-9-tuesday" and e.cycles.weekday=="II" then
                fill(2,"psalm","PSA 90:2; 90:3-4; 90:10; 90:14; 90:16","USCCB-060424")
            end
        end
        for j,r in ipairs(readings) do
            for k,form in ipairs(r.forms) do
                local ranges = {}
                for _,v in ipairs(form) do
                    table.insert(ranges,v.book:gsub("^book%.","").." "..v.from.."-"..v.to)
                end
                print(table.concat({day,e.season,e.cycles.sunday,e.cycles.weekday,i,m.kind,
                    m.celebration,m.common or "",j,r.slot:gsub("^slot%.",""),k,table.concat(ranges,";"),r.patch or ""},"\t"))
            end
        end
    end
end
