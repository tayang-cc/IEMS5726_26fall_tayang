import Foundation
import AVFoundation
let asset = AVURLAsset(url: URL(fileURLWithPath: CommandLine.arguments[1]))
let video = asset.tracks(withMediaType: .video)
let audio = asset.tracks(withMediaType: .audio)
let result: [String: Any] = ["duration_seconds": CMTimeGetSeconds(asset.duration), "video_tracks": video.count, "audio_tracks": audio.count, "width": video.first?.naturalSize.width ?? 0, "height": video.first?.naturalSize.height ?? 0]
print(String(data: try JSONSerialization.data(withJSONObject: result, options: [.sortedKeys]), encoding: .utf8)!)
