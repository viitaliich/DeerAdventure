import SpriteKit

// The beach ball. Any deer kicks it by running into it: the ball doesn't stop the deer, it flies off.
// It rolls far on sand, stops at once in the grass between the beach and the forest,
// and water washes it out onto the sand, far enough for the deer to reach it.
final class BallNode: SKSpriteNode {

    // `shore`: out of the water but nearer to it than `shoreMargin`, so still being washed out.
    enum Surface { case sand, grass, shore, water }

    static let shoreMargin: CGFloat = 18            // how far from the water it ends up; the deer's body reaches there

    // Where the ball is drawn in its texture (Tools/map_art/props.py, beach_ball), as fractions of the
    // sprite's size from its middle: the ball's centre and radius, and the shadow under it, where it meets the ground.
    private static let ballCenterY: CGFloat = 0.04
    private static let ballRadius: CGFloat = 0.36
    private static let groundY: CGFloat = -0.36

    private static let kickSpeed: (base: CGFloat, perDeerSpeed: CGFloat) = (70, 1.6)   // pt/s; the deer walks at 90
    private static let damping: [Surface: CGFloat] = [.sand: 1, .grass: 20, .shore: 3, .water: 3]
    private static let grassDepth: CGFloat = 10     // the farthest it gets into the grass from where it left the sand
    private static let washBack: CGFloat = 120      // pt/s²: how hard the water pushes it out
    private static let restSpeed: CGFloat = 4       // slower than this on land, it just stops

    private var lastOnSand: CGPoint                 // its ground point, the last time it was on sand
    private var lastDry: CGPoint                    // …and the last time it was well away from water

    // Takes the place of the plain sprite from the level file, as a child of `world`.
    init(replacing sprite: SKSpriteNode, in world: SKNode) {
        let position = sprite.parent.map { world.convert(sprite.position, from: $0) } ?? sprite.position
        lastOnSand = position
        lastDry = position
        super.init(texture: sprite.texture, color: .clear, size: sprite.size)
        name = sprite.name
        self.position = position
        lastOnSand = groundPoint
        lastDry = groundPoint
        sprite.removeFromParent()
        world.addChild(self)

        physicsBody = SKPhysicsBody(circleOfRadius: size.width * Self.ballRadius,
                                    center: CGPoint(x: 0, y: size.height * Self.ballCenterY))
        physicsBody?.categoryBitMask    = PhysicsCategory.ball
        physicsBody?.collisionBitMask   = PhysicsCategory.terrain | PhysicsCategory.world   // not water: it goes in and is washed back
        physicsBody?.contactTestBitMask = PhysicsCategory.player | PhysicsCategory.female | PhysicsCategory.mob
        physicsBody?.allowsRotation     = false
        physicsBody?.restitution        = 0.5
        physicsBody?.friction           = 0
        physicsBody?.linearDamping      = Self.damping[.sand] ?? 1
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    // Where it touches the ground, in the parent's coordinates.
    var groundPoint: CGPoint {
        CGPoint(x: position.x, y: position.y + size.height * Self.groundY)
    }

    // `contactPoint` is where the deer touched it, in the scene's coordinates.
    func kick(at contactPoint: CGPoint, by deerVelocity: CGVector) {
        guard let body = physicsBody, let scene, let parent else { return }
        let center = scene.convert(position, from: parent)
        let away = Self.unit(CGVector(dx: center.x - contactPoint.x, dy: center.y - contactPoint.y))
        let deerSpeed = hypot(deerVelocity.dx, deerVelocity.dy)
        // The way the deer was going, turned toward where on the ball it touched; straight off it if the deer stood still.
        var direction = away
        if deerSpeed > 1 {
            let along = Self.unit(deerVelocity)
            direction = Self.unit(CGVector(dx: away.dx + along.dx, dy: away.dy + along.dy))
            if direction == .zero { direction = along }
        }
        let speed = Self.kickSpeed.base + Self.kickSpeed.perDeerSpeed * deerSpeed
        body.velocity = CGVector(dx: direction.dx * speed, dy: direction.dy * speed)
    }

    // Every physics tick, with what is under it and, in or near water, the way out of it.
    func update(on surface: Surface, awayFromWater: CGVector, dt: CGFloat) {
        guard let body = physicsBody else { return }
        body.linearDamping = Self.damping[surface] ?? 1
        let ground = groundPoint
        switch surface {
        case .sand:
            lastOnSand = ground
            lastDry = ground
        case .grass:
            lastDry = ground
            // It never gets through the grass to the forest: past grassDepth it stops, unless it's heading back.
            let out = CGVector(dx: ground.x - lastOnSand.x, dy: ground.y - lastOnSand.y)
            let goingFarther = out.dx * body.velocity.dx + out.dy * body.velocity.dy > 0
            if hypot(out.dx, out.dy) > Self.grassDepth && goingFarther {
                body.velocity = .zero
            }
        case .shore, .water:
            // Away from the water nearby; so deep in it that there's water all round, back to where it was last dry.
            var out = Self.unit(awayFromWater)
            if out == .zero { out = Self.unit(CGVector(dx: lastDry.x - ground.x, dy: lastDry.y - ground.y)) }
            body.velocity.dx += out.dx * Self.washBack * dt
            body.velocity.dy += out.dy * Self.washBack * dt
        }
        if (surface == .sand || surface == .grass) && hypot(body.velocity.dx, body.velocity.dy) < Self.restSpeed {
            body.velocity = .zero
        }
    }

    private static func unit(_ v: CGVector) -> CGVector {
        let length = hypot(v.dx, v.dy)
        return length < 0.0001 ? .zero : CGVector(dx: v.dx / length, dy: v.dy / length)
    }
}
