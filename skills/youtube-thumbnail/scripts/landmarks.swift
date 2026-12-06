// print the face landmarks of the biggest face in an image as json, in pixels from the top left.
// regions: faceContour (jaw), outerLips, innerLips, nose, noseCrest, medianLine, leftEye, rightEye, leftEyebrow, rightEyebrow.
// usage: swift scripts/landmarks.swift <image> > out.json

import CoreImage
import Foundation
import Vision

guard CommandLine.arguments.count == 2, let image = CIImage(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1])) else {
    FileHandle.standardError.write("usage: landmarks.swift <image>\n".data(using: .utf8)!)
    exit(1)
}
let request = VNDetectFaceLandmarksRequest()
try VNImageRequestHandler(ciImage: image).perform([request])
guard let face = request.results?.max(by: { $0.boundingBox.width < $1.boundingBox.width }), let marks = face.landmarks else {
    FileHandle.standardError.write("no face\n".data(using: .utf8)!)
    exit(1)
}
let size = CGSize(width: image.extent.width, height: image.extent.height)
let regions: [(String, VNFaceLandmarkRegion2D?)] = [
    ("faceContour", marks.faceContour), ("outerLips", marks.outerLips), ("innerLips", marks.innerLips),
    ("nose", marks.nose), ("noseCrest", marks.noseCrest), ("medianLine", marks.medianLine),
    ("leftEye", marks.leftEye), ("rightEye", marks.rightEye), ("leftEyebrow", marks.leftEyebrow), ("rightEyebrow", marks.rightEyebrow),
]
var out: [String: [[Double]]] = [:]
for (name, region) in regions {
    guard let region else { continue }
    out[name] = region.pointsInImage(imageSize: size).map { [Double($0.x), Double(size.height - $0.y)] }
}
let data = try JSONSerialization.data(withJSONObject: out, options: [.sortedKeys])
print(String(data: data, encoding: .utf8)!)
