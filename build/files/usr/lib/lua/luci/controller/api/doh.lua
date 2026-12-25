module("luci.controller.api.doh", package.seeall)

function index()
	local page = node("api", "doh")
	page.target = firstchild()
	page.title = ""
	page.order = 500
	page.sysauth = "admin"
	page.sysauth_authenticator = "jsonauth"
	page.index = true
	entry({"api", "doh"}, firstchild(), "", 500)
	entry({"api", "doh", "status"}, call("getStatus"), "", 501)
	entry({"api", "doh", "check"}, call("checkResolver"), "", 502)
	entry({"api", "doh", "set"}, call("setConfig"), "", 503)
	entry({"web", "prosetting", "doh"}, template("web/setting/doh"), "DNS over HTTPS", 50)
end

local http = require("luci.http")

local function providers()
	local list = {}
	for line in io.lines("/usr/share/doh/providers") do
		local id, name, url = line:match("^([^|]+)|([^|]+)|([^|]+)|")
		if id then
			list[#list + 1] = {id = id, name = name, url = url}
		end
	end
	return list
end

-- No port or user name: the proxy only looks up plain host names on port 443.
local function validUrl(url)
	if #url > 200 then
		return false
	end
	local host = url:match("^https://([%w%.%-]+)/[%w%-%._~/]+$")
	if not host then
		return false
	end
	local a, b, c, d = host:match("^(%d+)%.(%d+)%.(%d+)%.(%d+)$")
	if a then
		return tonumber(a) <= 255 and tonumber(b) <= 255 and tonumber(c) <= 255 and tonumber(d) <= 255
	end
	if not host:match("%.[%w%-]*%a$") then
		return false
	end
	for label in (host .. "."):gmatch("([^%.]*)%.") do
		if label == "" or #label > 63 or label:match("^%-") or label:match("%-$") then
			return false
		end
	end
	return true
end

function getStatus()
	local uci = require("luci.model.uci").cursor()
	http.write_json({
		code = 0,
		enabled = uci:get("doh", "main", "enabled") == "1" and 1 or 0,
		provider = uci:get("doh", "main", "provider") or "cloudflare",
		url = uci:get("doh", "main", "custom_url") or "",
		providers = providers()
	})
end

-- Ask the proxy itself, so that a dnsmasq cache hit cannot hide a failure.
function checkResolver()
	local nixio = require("nixio")
	local query = "\18\52\1\0\0\1\0\0\0\0\0\0\7example\3com\0\0\1\0\1"
	local working = 0
	local sock = nixio.socket("inet", "dgram")
	if sock then
		sock:setopt("socket", "rcvtimeo", 3)
		if sock:connect("127.0.0.1", 5053) and sock:send(query) then
			local reply = sock:recv(1500)
			if reply and #reply >= 12 and reply:sub(1, 2) == query:sub(1, 2) and reply:byte(4) % 16 == 0 then
				working = 1
			end
		end
		sock:close()
	end
	http.write_json({code = 0, working = working})
end

function setConfig()
	local uci = require("luci.model.uci").cursor()
	local enabled = http.formvalue("enabled")
	local provider = http.formvalue("provider")
	local url = http.formvalue("url")
	local values = {}

	if enabled then
		if enabled ~= "0" and enabled ~= "1" then
			return http.write_json({code = 1, msg = "Invalid request"})
		end
		values.enabled = enabled
	end
	if provider == "custom" then
		url = (url or ""):match("^%s*(.-)%s*$")
		if not validUrl(url) then
			return http.write_json({code = 1, msg = "Enter a full DoH address without a port, for example https://dns.example.com/dns-query"})
		end
		values.provider = provider
		values.custom_url = url
	elseif provider then
		for _, p in ipairs(providers()) do
			if p.id == provider then
				values.provider = provider
			end
		end
		if not values.provider then
			return http.write_json({code = 1, msg = "Unknown resolver"})
		end
	end

	uci:section("doh", "doh", "main", values)
	uci:commit("doh")
	os.execute("/etc/init.d/doh restart >/dev/null 2>&1")
	http.write_json({code = 0})
end
