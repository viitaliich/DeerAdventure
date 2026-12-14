import SpriteKit

// Draw order by place on the ground: what stands lower on the map is nearer and covers what stands higher.
enum GroundDepth {
    // Always above trunks and bushes (0) and below tree crowns (500).
    private static let range: ClosedRange<CGFloat> = 20...220

    static func zPosition(groundY: CGFloat) -> CGFloat {
        min(max(120 - groundY * 0.1, range.lowerBound), range.upperBound)
    }
}

// Something tall the animals can pass both in front of and behind.
class DepthSortedNode: SKSpriteNode {

    // Where it meets the ground, as a fraction of its height from the bottom edge.
    var groundInset: CGFloat { 0.03 }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
    }

    func sortByDepth(in world: SKNode) {
        guard let parent else { return }
        let ground = CGPoint(x: frame.midX, y: frame.minY + frame.height * groundInset)
        zPosition = GroundDepth.zPosition(groundY: world.convert(ground, from: parent).y)
    }
}
