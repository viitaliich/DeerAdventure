import SpriteKit

// Water the animals can't wade into. The body follows the opaque part of the
// texture, so half-transparent shallows and wet sand stay walkable.
class WaterNode: SKSpriteNode {

    private static let alphaThreshold: Float = 0.5

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setupPhysics()
    }

    private func setupPhysics() {
        guard let texture else { return }
        physicsBody = SKPhysicsBody(texture: texture, alphaThreshold: Self.alphaThreshold, size: size)
        physicsBody?.isDynamic          = false
        physicsBody?.categoryBitMask    = PhysicsCategory.terrain
        physicsBody?.collisionBitMask   = PhysicsCategory.player | PhysicsCategory.female | PhysicsCategory.mob
        physicsBody?.contactTestBitMask = PhysicsCategory.none
    }
}
