import SpriteKit

// A big weeping willow. Its crown turns see-through while the player is behind it.
final class WillowNode: DepthSortedNode {

    private static let seeThroughAlpha: CGFloat = 0.5

    override var groundInset: CGFloat { 0.05 }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setupPhysics()
    }

    private func setupPhysics() {
        physicsBody = SKPhysicsBody(
            rectangleOf: CGSize(width: size.width * 0.14, height: size.height * 0.10),
            center: CGPoint(x: 0, y: size.height * (groundInset + 0.07 - 0.5))
        )
        physicsBody?.isDynamic          = false
        physicsBody?.categoryBitMask    = PhysicsCategory.terrain
        physicsBody?.collisionBitMask   = PhysicsCategory.player | PhysicsCategory.female | PhysicsCategory.mob
        physicsBody?.contactTestBitMask = PhysicsCategory.none
    }

    // Called every tick.
    func updateTransparency(around player: SKNode, in world: SKNode) {
        guard let parent else { return }
        let crown = frame.insetBy(dx: frame.width * 0.05, dy: 0)
        let hidesPlayer = zPosition > player.zPosition && crown.contains(parent.convert(player.position, from: world))
        alpha += ((hidesPlayer ? Self.seeThroughAlpha : 1) - alpha) * 0.12
    }
}
