-- Two-question probe for the LEVIACC scene. Paste into the OXI App's script
-- editor for this scene (live script loading, firmware 1.3.x) and watch the
-- page header on the device -- no App console needed.
--
-- Q1. Can a script write an ORDINARY CC encoder's stored value?
--     controller.setByIndex is documented as acting on "a control" by page
--     and position, but the API docs never confirm it reaches ordinary CC
--     destinations rather than only Script ones. If it does, LEVIACC needs
--     no restructuring: the 106 CC encoders stay exactly as they are and a
--     sync script just writes their values.
--
--     Go to page 2 (OSC1-4). The header should read "seed p2e1".
--     Now turn the top-left encoder (O1Lv, CC 24) one click and watch the
--     synth, or a MIDI monitor:
--         sends ~65  -> setByIndex works on ordinary controls.  (the win)
--         sends ~1   -> it does not; encoders must become Script type.
--
-- Q2. Does a 4011-byte SysEx patch dump reach controller.onSysex?
--     Inbound SysEx is confirmed over USB at 6 bytes. Our dump is 4011, and
--     no size limit is documented. The transport is unverified too: only USB
--     has been tested, never TRS.
--
--     Press Send SysEx on the Leviasynth. The header shows count and length:
--     Header reads "<count>/<framed>f <total>b", e.g. "6/6f 6098b".
--         framed == count -> every delivery is a complete F0..F7 message
--         framed <  count -> the firmware hands over chunks to reassemble
--         total           -> compare with the USB capture, which was
--                            4011 + 1888 = 5899 bytes in Single mode
--
--     MEASURED: SysEx Port = USB delivers nothing, because USB goes to the
--     Mac rather than the E16. SysEx Port = MIDI OUT does reach the script
--     over TRS -- a transport the community notes list as unmeasured.

local TARGET_PAGE  = 2      -- OSC1-4
local TARGET_INDEX = 1      -- top-left encoder, O1Lv, CC 24
local SEED         = 8192   -- half of the 14-bit 0..16383 range

local syx_count  = 0
local syx_bytes  = 0   -- cumulative, to compare against the USB dump total
local syx_framed = 0   -- deliveries that are a complete F0..F7 message
local seeded     = false

local function seed()
    controller.setByIndex(TARGET_PAGE, TARGET_INDEX, "v", SEED)
    seeded = true
    page.setTitle(string.format("seed p%de%d", TARGET_PAGE, TARGET_INDEX))
end

function page.onInit()
    syx_count = 0
    seeded = false
    page.setTitle("probe ready")
    seed()
end

-- Re-seed whenever the target page is opened, so the test can be repeated
-- without reloading the script.
function page.onPageChange(prev, new)
    if new == TARGET_PAGE then
        seed()
    end
end

-- Report what actually arrives, including the framing bytes.
function controller.onSysex(b)
    syx_count = syx_count + 1
    syx_bytes = syx_bytes + #b
    if b[1] == 0xF0 and b[#b] == 0xF7 then
        syx_framed = syx_framed + 1
    end
    -- "6/6f 6098b" is 10 chars, inside the 15-char header cap.
    --   framed == count -> each delivery is a whole SysEx message
    --   framed <  count -> the firmware hands over chunks to reassemble
    page.setTitle(string.format("%d/%df %db", syx_count, syx_framed,
                                syx_bytes))
end

-- Press any encoder to clear the counters and re-measure a dump without
-- reloading the script.
function controller.onEncoderPress(enc)
    syx_count, syx_bytes, syx_framed = 0, 0, 0
    page.setTitle("counters clear")
end

-- Watch what the target encoder reports when turned. An ordinary control
-- reports id 255 and is identified by page and index.
function controller.onEncoderTurn(enc)
    if enc.page == TARGET_PAGE and enc.index == TARGET_INDEX then
        page.setTitle(string.format("v%d s%d", enc.value, enc.scaled))
    end
end
