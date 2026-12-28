import AppKit
import Foundation

let task = Process()
let bundle = Bundle.main
task.executableURL = URL(fileURLWithPath: "/usr/bin/python3")
task.arguments = [bundle.resourceURL!.appendingPathComponent("gyrolab").path, "steam"] + (bundle.bundleIdentifier?.hasSuffix(".sikarugir") == true ? ["--sikarugir"] : [])
var env = ProcessInfo.processInfo.environment
env["PATH"] = "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
task.environment = env
let errors = Pipe()
task.standardError = errors
task.standardOutput = FileHandle.nullDevice
func failure(_ message: String) {
    let alert = NSAlert()
    alert.messageText = "GyroLab could not start Steam"
    alert.informativeText = message
    NSApplication.shared.activate(ignoringOtherApps: true)
    alert.runModal()
}
do {
    try task.run()
    task.waitUntilExit()
    if task.terminationStatus != 0 {
        let data = errors.fileHandleForReading.availableData
        failure(String(decoding: data.prefix(1024), as: UTF8.self))
    }
} catch {
    failure(error.localizedDescription)
}
