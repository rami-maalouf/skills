// cut a person out of a real frame with apple vision. no model download, runs on this mac.
//
// usage:
//   swift scripts/cutout.swift <in.jpg> <out.png> [--mode subject|person|person+zone] [--keep x,y ...] [--zone x0,y0,x1,y1]
//
//   subject (default): vision's subject lifting. keeps objects too, so a mic stays in front of the person (and sometimes a chair)
//   person:            person segmentation only (accurate quality). drops the mic
//   person+zone:       the person, plus the subject mask inside the --zone boxes only. use it to keep the mic and drop the chair
//   --keep x,y:        subject mode only. keep the instances under these points (0..1 from the top left).
//                      without it, every instance is kept
//   --zone x0,y0,x1,y1: a box in 0..1 from the top left, for person+zone. give several to keep their union

import AppKit
import CoreImage
import Foundation
import Vision

func fail(_ message: String) -> Never {
    FileHandle.standardError.write((message + "\n").data(using: .utf8)!)
    exit(1)
}

func numbers(_ text: String, _ count: Int) -> [Double] {
    let parts = text.split(separator: ",").compactMap { Double($0) }
    guard parts.count == count else { fail("expected \(count) numbers: \(text)") }
    return parts
}

var args = Array(CommandLine.arguments.dropFirst())
guard args.count >= 2 else { fail("usage: cutout.swift <in> <out.png> [--mode subject|person|person+zone] [--keep x,y ...] [--zone x0,y0,x1,y1]") }
let input = URL(fileURLWithPath: args.removeFirst())
let output = URL(fileURLWithPath: args.removeFirst())
var mode = "subject"
var keep: [CGPoint] = []
var zones: [[Double]] = []
while !args.isEmpty {
    let flag = args.removeFirst()
    switch flag {
    case "--mode":
        mode = args.removeFirst()
    case "--keep":
        while let next = args.first, !next.hasPrefix("--") {
            args.removeFirst()
            let p = numbers(next, 2)
            keep.append(CGPoint(x: p[0], y: p[1]))
        }
    case "--zone":
        zones.append(numbers(args.removeFirst(), 4))
    default:
        fail("unknown flag: \(flag)")
    }
}

guard let image = CIImage(contentsOf: input) else { fail("cannot read \(input.path)") }
let handler = VNImageRequestHandler(ciImage: image)
let context = CIContext()
let extent = image.extent

func personMask() throws -> CIImage {
    let request = VNGeneratePersonSegmentationRequest()
    request.qualityLevel = .accurate
    request.outputPixelFormat = kCVPixelFormatType_OneComponent8
    try handler.perform([request])
    guard let buffer = request.results?.first?.pixelBuffer else { fail("no person found") }
    let small = CIImage(cvPixelBuffer: buffer)
    return small.transformed(by: CGAffineTransform(
        scaleX: extent.width / small.extent.width, y: extent.height / small.extent.height))
}

func subjectMask() throws -> CIImage {
    let request = VNGenerateForegroundInstanceMaskRequest()
    try handler.perform([request])
    guard let result = request.results?.first else { fail("no subject found") }
    var instances = result.allInstances
    if !keep.isEmpty {
        // the instance mask holds one label per pixel: 0 is the background
        let labels = result.instanceMask
        CVPixelBufferLockBaseAddress(labels, .readOnly)
        let width = CVPixelBufferGetWidth(labels), height = CVPixelBufferGetHeight(labels)
        let row = CVPixelBufferGetBytesPerRow(labels)
        let base = CVPixelBufferGetBaseAddress(labels)!.assumingMemoryBound(to: UInt8.self)
        var picked = IndexSet()
        for p in keep {
            let x = min(width - 1, Int(p.x * Double(width))), y = min(height - 1, Int(p.y * Double(height)))
            let label = Int(base[y * row + x])
            if label > 0 { picked.insert(label) }
        }
        CVPixelBufferUnlockBaseAddress(labels, .readOnly)
        guard !picked.isEmpty else { fail("no instance under the --keep points") }
        instances = picked
    }
    print("instances: all \(Array(result.allInstances)), kept \(Array(instances))")
    return CIImage(cvPixelBuffer: try result.generateScaledMaskForImage(forInstances: instances, from: handler))
}

var mask: CIImage
switch mode {
case "person":
    mask = try personMask()
case "subject":
    mask = try subjectMask()
case "person+zone":
    guard !zones.isEmpty else { fail("person+zone needs --zone x0,y0,x1,y1") }
    var inZone = CIImage(color: .black).cropped(to: extent)
    for z in zones {
        // core image puts y = 0 at the bottom, the zone is given from the top
        let box = CGRect(x: z[0] * extent.width, y: (1 - z[3]) * extent.height,
                         width: (z[2] - z[0]) * extent.width, height: (z[3] - z[1]) * extent.height)
        inZone = CIImage(color: .white).cropped(to: box).composited(over: inZone)
    }
    let objects = CIFilter(name: "CIMultiplyCompositing", parameters: [
        kCIInputImageKey: try subjectMask(), kCIInputBackgroundImageKey: inZone])!.outputImage!
    mask = CIFilter(name: "CIMaximumCompositing", parameters: [
        kCIInputImageKey: objects, kCIInputBackgroundImageKey: try personMask()])!.outputImage!.cropped(to: extent)
default:
    fail("unknown mode: \(mode)")
}

let clear = CIImage(color: .clear).cropped(to: extent)
guard let blend = CIFilter(name: "CIBlendWithMask", parameters: [
    kCIInputImageKey: image, kCIInputBackgroundImageKey: clear, kCIInputMaskImageKey: mask,
])?.outputImage else { fail("blend failed") }
try context.writePNGRepresentation(
    of: blend, to: output, format: .RGBA8, colorSpace: CGColorSpace(name: CGColorSpace.sRGB)!)
print("wrote \(output.path) \(Int(extent.width))x\(Int(extent.height))")
