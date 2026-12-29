import SpriteKit

final class PlayerNode: SKSpriteNode {

    private static let visualSize  = CGSize(width: 48, height: 48)
    private static let physicsSize = CGSize(width: 32, height: 32)
    private static let atlas       = SKTextureAtlas(named: "player")

    private static let walkTimePerFrame: TimeInterval = 0.05   // 16 frames ≈ 0.8 s per stride
    private static let idleTimePerFrame: TimeInterval = 0.12
    // How much the other axis must dominate before switching between side and front/back,
    // so diagonal input doesn't flicker the animation.
    private static let directionHysteresis: CGFloat = 1.2

    private enum Direction: String, CaseIterable { case front, back, side }
    private enum Motion: String, CaseIterable { case idle, walk }

    private var direction: Direction = .front
    private var motion: Motion = .idle

    // Rendered by Tools/deer_anim/generate.py as deer_<motion>_<direction>_NN; side frames face left.
    private static let textures: [Motion: [Direction: [SKTexture]]] = {
        var result: [Motion: [Direction: [SKTexture]]] = [:]
        for motion in Motion.allCases {
            for direction in Direction.allCases {
                result[motion, default: [:]][direction] = frames(prefix: "deer_\(motion.rawValue)_\(direction.rawValue)_")
            }
        }
        return result
    }()

    private static func frames(prefix: String) -> [SKTexture] {
        atlas.textureNames
            .filter { $0.hasPrefix(prefix) }
            .sorted()
            .map { atlas.textureNamed($0) }
    }

    init() {
        let texture = Self.textures[.idle]?[.front]?.first
        super.init(texture: texture, color: .clear, size: Self.visualSize)
        setup()
    }

    required init?(coder: NSCoder) {
        super.init(coder: coder)
        setup()
    }

    private func setup() {
        name = "player"
        zPosition = 20

        physicsBody = SKPhysicsBody(rectangleOf: Self.physicsSize)
        physicsBody?.categoryBitMask    = PhysicsCategory.player
        physicsBody?.collisionBitMask   = PhysicsCategory.terrain | PhysicsCategory.water | PhysicsCategory.world
        physicsBody?.contactTestBitMask = PhysicsCategory.female
        physicsBody?.allowsRotation     = false
        physicsBody?.linearDamping      = 10

        playAnimation()
    }

    func move(input: CGVector) {
        let length = hypot(input.dx, input.dy)
        guard length > 0.0001 else {
            physicsBody?.velocity = .zero
            setMotion(.idle, direction: direction)
            return
        }
        physicsBody?.velocity = CGVector(dx: input.dx / length * 90, dy: input.dy / length * 90)
        setMotion(.walk, direction: updatedDirection(for: input))
    }

    // Stands still, turned toward `point` (in the parent's coordinates).
    func stop(facing point: CGPoint) {
        physicsBody?.velocity = .zero
        setMotion(.idle, direction: updatedDirection(for: CGVector(dx: point.x - position.x, dy: point.y - position.y)))
    }

    private func updatedDirection(for input: CGVector) -> Direction {
        let dx = abs(input.dx), dy = abs(input.dy)
        let side = direction == .side ? dy <= dx * Self.directionHysteresis
                                      : dx > dy * Self.directionHysteresis
        if side {
            xScale = input.dx > 0 ? -1 : 1
            return .side
        }
        xScale = 1
        return input.dy > 0 ? .back : .front
    }

    private func setMotion(_ newMotion: Motion, direction newDirection: Direction) {
        guard newMotion != motion || newDirection != direction else { return }
        // All walk cycles share the same leg timing, so turning keeps the stride going.
        let start = newMotion == motion ? currentFrameIndex() : 0
        motion = newMotion
        direction = newDirection
        playAnimation(startingAt: start)
    }

    private func playAnimation(startingAt start: Int = 0) {
        guard let frames = Self.textures[motion]?[direction], !frames.isEmpty else { return }
        let i = start % frames.count
        let loop = Array(frames[i...] + frames[..<i])
        let timePerFrame = motion == .walk ? Self.walkTimePerFrame : Self.idleTimePerFrame
        run(.repeatForever(.animate(with: loop, timePerFrame: timePerFrame)), withKey: "anim")
    }

    private func currentFrameIndex() -> Int {
        guard let texture, let frames = Self.textures[motion]?[direction] else { return 0 }
        return frames.firstIndex(of: texture) ?? 0
    }
}
