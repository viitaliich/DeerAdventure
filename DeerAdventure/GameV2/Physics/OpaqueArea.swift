import SpriteKit

// Where some sprites aren't see-through: the beach's sand and the water, so the ball knows what it's on.
// Their textures are read once, at about a sample per point, so asking about a point is cheap.
struct OpaqueArea {

    private struct Piece {
        let sprite: SKSpriteNode
        let columns: Int
        let rows: Int
        let opaque: [Bool]          // row by row, from the top
    }

    private let pieces: [Piece]

    init(sprites: [SKSpriteNode]) {
        pieces = sprites.compactMap(Self.piece)
    }

    private static func piece(of sprite: SKSpriteNode) -> Piece? {
        guard let image = sprite.texture?.cgImage() else { return nil }
        let columns = max(1, Int(sprite.size.width.rounded()))
        let rows = max(1, Int(sprite.size.height.rounded()))
        var rgba = [UInt8](repeating: 0, count: columns * rows * 4)
        let drawn = rgba.withUnsafeMutableBytes { buffer -> Bool in
            guard let context = CGContext(data: buffer.baseAddress, width: columns, height: rows, bitsPerComponent: 8,
                                          bytesPerRow: columns * 4, space: CGColorSpaceCreateDeviceRGB(),
                                          bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue) else { return false }
            context.draw(image, in: CGRect(x: 0, y: 0, width: columns, height: rows))
            return true
        }
        guard drawn else { return nil }
        let opaque = stride(from: 3, to: rgba.count, by: 4).map { rgba[$0] >= 128 }
        return Piece(sprite: sprite, columns: columns, rows: rows, opaque: opaque)
    }

    // `point` is in `node`'s coordinates.
    func contains(_ point: CGPoint, in node: SKNode) -> Bool {
        pieces.contains { piece in
            let sprite = piece.sprite
            let local = sprite.convert(point, from: node)
            let u = local.x / sprite.size.width + sprite.anchorPoint.x      // 0…1, left to right
            let v = local.y / sprite.size.height + sprite.anchorPoint.y     // 0…1, bottom to top
            guard u >= 0, u < 1, v >= 0, v < 1 else { return false }
            let column = Int(u * CGFloat(piece.columns))
            let row = min(Int((1 - v) * CGFloat(piece.rows)), piece.rows - 1)
            return piece.opaque[row * piece.columns + column]
        }
    }
}
