// Read the text in one image with Apple's Vision text recognition. Usage: ocr <image> [languages, comma separated]
// Prints the recognised lines, top to bottom, joined by a space (an empty line when there is no text).
import Foundation
import Vision
import AppKit
let a = CommandLine.arguments
guard a.count > 1, let img = NSImage(contentsOfFile: a[1]), let cg = img.cgImage(forProposedRect: nil, context: nil, hints: nil) else { print(""); exit(0) }
let req = VNRecognizeTextRequest()
req.recognitionLevel = .accurate
req.usesLanguageCorrection = true
if a.count > 2 { req.recognitionLanguages = a[2].split(separator: ",").map(String.init) }
try? VNImageRequestHandler(cgImage: cg, options: [:]).perform([req])
let lines = (req.results ?? []).filter { ($0.topCandidates(1).first?.confidence ?? 0) > 0.4 }
  .sorted { $0.boundingBox.minY > $1.boundingBox.minY }
  .compactMap { $0.topCandidates(1).first?.string }
print(lines.joined(separator: " "))
