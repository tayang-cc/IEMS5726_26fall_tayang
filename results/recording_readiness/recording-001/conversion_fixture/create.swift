// Synthetic two-second colour + tone fixture. Does not capture a screen or microphone.
import Foundation
import AVFoundation
import CoreVideo

let directory = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
try FileManager.default.createDirectory(at: directory, withIntermediateDirectories: true)
let silentURL = directory.appendingPathComponent("synthetic-video.mov")
let toneURL = directory.appendingPathComponent("synthetic-tone.wav")
let sourceURL = directory.appendingPathComponent("synthetic-source.mov")
let writer = try AVAssetWriter(outputURL: silentURL, fileType: .mov)
let input = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: 640, AVVideoHeightKey: 360])
let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB, kCVPixelBufferWidthKey as String: 640, kCVPixelBufferHeightKey as String: 360])
writer.add(input)
guard writer.startWriting() else { fatalError("Video writer failed") }
writer.startSession(atSourceTime: .zero)
for index in 0..<60 {
    while !input.isReadyForMoreMediaData { Thread.sleep(forTimeInterval: 0.001) }
    var frame: CVPixelBuffer?
    CVPixelBufferCreate(kCFAllocatorDefault, 640, 360, kCVPixelFormatType_32ARGB, nil, &frame)
    let buffer = frame!
    CVPixelBufferLockBaseAddress(buffer, [])
    memset(CVPixelBufferGetBaseAddress(buffer), Int32(70 + index), CVPixelBufferGetBytesPerRow(buffer) * 360)
    CVPixelBufferUnlockBaseAddress(buffer, [])
    guard adaptor.append(buffer, withPresentationTime: CMTime(value: Int64(index), timescale: 30)) else { fatalError("Frame append failed") }
}
input.markAsFinished()
let videoDone = DispatchSemaphore(value: 0)
writer.finishWriting { videoDone.signal() }
videoDone.wait()
guard writer.status == .completed else { fatalError("Video encoding failed") }
func writeTone() throws {
    let audio = try AVAudioFile(forWriting: toneURL, settings: [AVFormatIDKey: kAudioFormatLinearPCM, AVSampleRateKey: 48000, AVNumberOfChannelsKey: 1, AVLinearPCMBitDepthKey: 16, AVLinearPCMIsFloatKey: false, AVLinearPCMIsBigEndianKey: false])
    let buffer = AVAudioPCMBuffer(pcmFormat: audio.processingFormat, frameCapacity: 96000)!
    buffer.frameLength = 96000
    for index in 0..<96000 { buffer.floatChannelData![0][index] = Float(0.1 * sin(2 * Double.pi * 440 * Double(index) / 48000)) }
    try audio.write(from: buffer)
}
try writeTone()
let video = AVURLAsset(url: silentURL)
let audio = AVURLAsset(url: toneURL)
let composition = AVMutableComposition()
let duration = video.duration
try composition.addMutableTrack(withMediaType: .video, preferredTrackID: kCMPersistentTrackID_Invalid)!.insertTimeRange(CMTimeRange(start: .zero, duration: duration), of: video.tracks(withMediaType: .video)[0], at: .zero)
try composition.addMutableTrack(withMediaType: .audio, preferredTrackID: kCMPersistentTrackID_Invalid)!.insertTimeRange(CMTimeRange(start: .zero, duration: duration), of: audio.tracks(withMediaType: .audio)[0], at: .zero)
let export = AVAssetExportSession(asset: composition, presetName: AVAssetExportPresetHighestQuality)!
export.outputURL = sourceURL
export.outputFileType = .mov
let complete = DispatchSemaphore(value: 0)
export.exportAsynchronously { complete.signal() }
complete.wait()
guard export.status == .completed else { fatalError("Fixture mux failed: \(String(describing: export.error))") }
print("Synthetic colour/tone MOV fixture written; no real screen or microphone captured.")
