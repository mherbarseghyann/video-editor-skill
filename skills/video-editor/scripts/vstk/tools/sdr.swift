// HDR (HLG) -> SDR BT.709 H.264 with Apple's own tone mapping, high bitrate, video only. Usage: sdr <in> <out.mp4> <bitrate>
import AVFoundation
let a = CommandLine.arguments
let asset = AVURLAsset(url: URL(fileURLWithPath: a[1]))
let track = asset.tracks(withMediaType: .video)[0]
let out = URL(fileURLWithPath: a[2]); try? FileManager.default.removeItem(at: out)
let color: [String: Any] = [AVVideoColorPrimariesKey: AVVideoColorPrimaries_ITU_R_709_2, AVVideoTransferFunctionKey: AVVideoTransferFunction_ITU_R_709_2, AVVideoYCbCrMatrixKey: AVVideoYCbCrMatrix_ITU_R_709_2]
let reader = try! AVAssetReader(asset: asset)
let ro = AVAssetReaderTrackOutput(track: track, outputSettings: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_420YpCbCr8BiPlanarVideoRange, AVVideoColorPropertiesKey: color])
ro.alwaysCopiesSampleData = false; reader.add(ro)
let writer = try! AVAssetWriter(outputURL: out, fileType: .mp4)
let size = track.naturalSize
let wi = AVAssetWriterInput(mediaType: .video, outputSettings: [AVVideoCodecKey: AVVideoCodecType.h264, AVVideoWidthKey: size.width, AVVideoHeightKey: size.height, AVVideoColorPropertiesKey: color,
  AVVideoCompressionPropertiesKey: [AVVideoAverageBitRateKey: Int(a[3])!, AVVideoProfileLevelKey: AVVideoProfileLevelH264HighAutoLevel, AVVideoExpectedSourceFrameRateKey: 30, AVVideoMaxKeyFrameIntervalKey: 30]])
wi.transform = track.preferredTransform; wi.expectsMediaDataInRealTime = false; writer.add(wi)
reader.startReading(); writer.startWriting(); writer.startSession(atSourceTime: .zero)
let done = DispatchSemaphore(value: 0); var n = 0
wi.requestMediaDataWhenReady(on: DispatchQueue(label: "w")) {
  while wi.isReadyForMoreMediaData {
    if let s = ro.copyNextSampleBuffer() { wi.append(s); n += 1 } else { wi.markAsFinished(); writer.finishWriting { done.signal() }; return }
  }
}
done.wait()
print(writer.status == .completed ? "ok \(n) frames" : "failed \(String(describing: writer.error)) \(String(describing: reader.error))")
