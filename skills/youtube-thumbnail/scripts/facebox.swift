// print the face boxes in an image, in pixels from the top left, so a layout can place a face exactly.
// usage: swift scripts/facebox.swift <image> [<image> ...]

import CoreImage
import Foundation
import Vision

for path in CommandLine.arguments.dropFirst() {
    guard let image = CIImage(contentsOf: URL(fileURLWithPath: path)) else { print("\(path): cannot read"); continue }
    let request = VNDetectFaceRectanglesRequest()
    try VNImageRequestHandler(ciImage: image).perform([request])
    let w = image.extent.width, h = image.extent.height
    for face in request.results ?? [] {
        let b = face.boundingBox
        let x = Int(b.minX * w), y = Int((1 - b.maxY) * h), fw = Int(b.width * w), fh = Int(b.height * h)
        print("\(path): \(Int(w))x\(Int(h)) face x=\(x) y=\(y) w=\(fw) h=\(fh) center=(\(x + fw / 2),\(y + fh / 2))")
    }
}
