.pragma library

// Device IDs, not names or array positions: identical model names are common.
function key(device) {
    if (!device || !device.id) return ""
    const value = device.id
    // Qt exposes QByteArray as ArrayBuffer in QML on some versions/platforms.
    // String(ArrayBuffer) would give the same ID for every audio device.
    if (value instanceof ArrayBuffer || ArrayBuffer.isView(value)) {
        const data = value instanceof ArrayBuffer ? new Uint8Array(value)
                   : new Uint8Array(value.buffer, value.byteOffset, value.byteLength)
        if (!data.length) return ""
        let hex = ""
        for (let i = 0; i < data.length; ++i) hex += data[i].toString(16).padStart(2, "0")
        return "b:" + hex
    }
    return String(value) ? "s:" + String(value) : ""
}

function resolve(devices, systemDefault, preferred) {
    const rows = [{k: "", t: "Автоматично · " + ((systemDefault && systemDefault.description) || "системний вихід"), icon: "volume"}]
    let match = null
    for (let i = 0; i < devices.length; ++i) {
        const device = devices[i], id = key(device)
        if (!id) continue
        rows.push({k: id, t: device.description || "Аудіопристрій", icon: "volume", sub: device.isDefault ? "системний" : ""})
        if (preferred && id === preferred) match = device
    }
    // Keep the explicit preference: on unplug use the current system default;
    // when the selected device comes back, restore it automatically.
    const current = match || systemDefault
    return {device: current, rows: rows, missing: !!preferred && !match,
            name: (current && current.description) || "Немає пристроїв"}
}
