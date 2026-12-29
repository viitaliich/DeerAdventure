import SpriteKit

final class GameSceneV2: SKScene {
    weak var overlayModel: GenesisOverlayModel?

    private static let topScoreDefaultsKey = "GenesisTopScoreV2"

    enum Biome: CaseIterable {
        case lake, forest, snow, ocean

        var title: String {
            switch self {
            case .lake:   return "Lake"
            case .forest: return "Forest"
            case .snow:   return "Snow"
            case .ocean:  return "Ocean"
            }
        }

        var levelFileName: String {
            switch self {
            case .lake:   return "LakeLevel"
            case .forest: return "ForestLevel"
            case .snow:   return "SnowLevel"
            case .ocean:  return "OceanLevel"
            }
        }
    }

    private enum State { case menu, playing, paused, gameOver, cutscene }

    private static let zoom: CGFloat = 0.6
    private static let cutsceneZoom: CGFloat = 0.3
    private static let cameraMoveDuration: TimeInterval = 1.2
    // How near the player's feet must come to the couple for the button to show, and how far to hide it again.
    private static let interactionReach: (show: CGFloat, hide: CGFloat) = (85, 105)

    // MARK: - Nodes

    private let worldNode    = SKNode()
    private let cameraNode   = SKCameraNode()
    private var levelNode: SKNode?
    // Playable area from the level's "worldBounds" node; nil for levels without one.
    private var worldBounds: CGRect?
    private var willows: [WillowNode] = []

    // The couple on the pier: walk up to them and press the button over their heads to watch them up close.
    private struct Interaction {
        let spot: CGPoint       // where they sit
        let top: CGPoint        // over their heads, where the button goes
        let focus: CGPoint      // what the camera centres on in the cutscene
        let heads: [Speaker: CGPoint]   // the tops of their heads, where the speech bubbles' tails point
    }

    // What the couple say in the cutscene, one line after another, each in a bubble over the speaker's head.
    private enum Speaker { case girl, boy }
    private static let coupleDialogue: [(speaker: Speaker, text: String)] = [
        (.girl, "damn"),
        (.boy, "What?"),
        (.girl, "What is hlupaye nahuy?"),
        (.boy, "Lake! Terebovlya Lake!"),
        (.girl, "Mmmm"),
    ]
    private var interaction: Interaction?
    private var interactButton: InteractionPromptNode?     // over the couple, on the map
    private var backButton: InteractionPromptNode?         // in the cutscene, where the joystick is: on the camera, so fixed on screen
    private var backButtonViewPosition: CGPoint?           // the joystick's centre in the view, as the overlay reports it
    private var speechBubble: SpeechBubbleNode?
    private var ball: BallNode?
    private var beachSand: OpaqueArea?                     // where the ball rolls freely; off it, it's grass
    private var water: OpaqueArea?                         // the WaterNodes' opaque part: where their bodies stop the deer

    // MARK: - Entities

    private var playerNode: PlayerNode?
    private var females: [FemaleNode] = []
    private var mobs: [MobNode] = []

    // MARK: - State

    private var state: State = .menu
    private var selectedBiome: Biome = .lake

    private var population: Int = 2
    private var breedingBirthMultiplier: Int = 1
    private var topScore: Int = UserDefaults.standard.integer(forKey: GameSceneV2.topScoreDefaultsKey)
    private var timeRemaining: Int = GameBalance.gameDuration

    private var stateTick: Int = 0
    private var accumulator: TimeInterval = 0
    private var lastUpdateTime: TimeInterval = 0
    private let fixedStep: TimeInterval = 1.0 / 60.0

    private var inputVector = CGVector.zero

    private let soundManager = SoundManager()

    deinit { soundManager.stopAll() }

    // MARK: - Setup

    // Scene entry point. Lifecycle method.
    override func didMove(to view: SKView) {
        scaleMode = .resizeFill
        backgroundColor = .black
        physicsWorld.gravity = .zero
        physicsWorld.contactDelegate = self

        addChild(worldNode)
        addChild(cameraNode)
        camera = cameraNode
        cameraNode.setScale(Self.zoom)

        startGame(with: .lake)
    }

    // MARK: - Game lifecycle

    func startGame(with biome: Biome) {
        // TODO: split functionality to smaller methods.
        selectedBiome = biome
        state = .playing
        stateTick = 0
        population = 2
        timeRemaining = GameBalance.gameDuration
        inputVector = .zero

        clearWorld()
        loadLevel(biome)
        spawnInitialEntities()

        // TODO: maybe rewrite state with GameplayKit?
        overlayModel?.isPlaying = true
        overlayModel?.isGameOver = false
        overlayModel?.isPaused = false
        overlayModel?.isInCutscene = false
        overlayModel?.biomeTitle = biome.title

        soundManager.playLoop("theme")
        soundManager.playOneShot("start", volume: 0.95)
        updateHUD()
    }

    private func clearWorld() {
        levelNode?.removeFromParent()
        levelNode = nil
        willows.removeAll()
        females.removeAll()
        mobs.removeAll()
        playerNode = nil
        interactButton?.removeFromParent()
        interactButton = nil
        backButton?.removeFromParent()
        backButton = nil
        interaction = nil
        removeAction(forKey: "dialogue")
        speechBubble?.removeFromParent()
        speechBubble = nil
        ball?.removeFromParent()
        ball = nil
        beachSand = nil
        water = nil
        cameraNode.removeAllActions()
        cameraNode.setScale(Self.zoom)
        physicsWorld.speed = 1
    }

    private func loadLevel(_ biome: Biome) {
        guard let scene = SKScene(fileNamed: biome.levelFileName) else {
            // Уровень ещё не создан — ставим пустой placeholder
            let placeholder = SKNode()
            worldNode.addChild(placeholder)
            levelNode = placeholder
            return
        }

        let container = SKNode()
        for child in scene.children {
            child.removeFromParent()
            container.addChild(child)
        }
        worldNode.addChild(container)
        levelNode = container
        setupWorldBounds()
        setupDepthSorting()
        setupInteraction()
        setupBeach()
    }

    private func setupDepthSorting() {
        levelNode?.enumerateChildNodes(withName: ".//*") { [unowned self] node, _ in
            guard let node = node as? DepthSortedNode else { return }
            node.sortByDepth(in: worldNode)
            if let willow = node as? WillowNode { willows.append(willow) }
        }
    }

    private func setupWorldBounds() {
        guard let levelNode, let boundsNode = levelNode.childNode(withName: "worldBounds") else {
            worldBounds = nil
            return
        }
        let rect = boundsNode.frame
        worldBounds = rect

        let edge = SKNode()
        edge.name = "worldEdge"
        edge.physicsBody = SKPhysicsBody(edgeLoopFrom: rect)
        edge.physicsBody?.categoryBitMask = PhysicsCategory.world
        levelNode.addChild(edge)
    }

    private func setupInteraction() {
        guard let couple = levelNode?.childNode(withName: ".//Couple"), let parent = couple.parent else { return }
        let frame = couple.calculateAccumulatedFrame()
        var heads: [Speaker: CGPoint] = [:]
        for (speaker, name) in [(Speaker.girl, "Girl"), (.boy, "Boy")] {
            guard let person = couple.childNode(withName: name) else { continue }
            heads[speaker] = worldNode.convert(CGPoint(x: person.frame.midX, y: person.frame.maxY), from: couple)
        }
        interaction = Interaction(
            spot: worldNode.convert(couple.position, from: parent),
            top: worldNode.convert(CGPoint(x: couple.position.x, y: frame.maxY), from: parent),
            focus: worldNode.convert(CGPoint(x: couple.position.x, y: frame.midY), from: parent),
            heads: heads
        )
        let interactButton = InteractionPromptNode()
        worldNode.addChild(interactButton)
        self.interactButton = interactButton
        let backButton = InteractionPromptNode()
        cameraNode.addChild(backButton)
        self.backButton = backButton
    }

    private func spawnInitialEntities() {
        let spawnPos = spawnPoint(named: "playerSpawn") ?? CGPoint(x: 200, y: 200)  // TODO: maybe remove default values?
        let femalePos = spawnPoint(named: "femaleSpawn") ?? CGPoint(x: 250, y: 250)

        let p = PlayerNode()
        p.position = spawnPos
        worldNode.addChild(p)
        playerNode = p

        let f = FemaleNode()
        f.position = femalePos
        worldNode.addChild(f)
        females.append(f)

        cameraNode.position = clampedPosition(spawnPos)
    }

    private func spawnPoint(named name: String) -> CGPoint? {
        levelNode?.childNode(withName: name)?.position
    }

    // MARK: - Game loop

    override func update(_ currentTime: TimeInterval) {
        let delta: TimeInterval
        if lastUpdateTime == 0 {
            delta = fixedStep
        } else {
            delta = min(0.1, currentTime - lastUpdateTime)
        }
        lastUpdateTime = currentTime
        accumulator += delta

        while accumulator >= fixedStep {
            fixedUpdate()
            accumulator -= fixedStep
        }
    }

    // In a cutscene the world stands still but the game clock keeps running.
    private func fixedUpdate() {
        guard state == .playing || state == .cutscene else { return }
        stateTick += 1

        if state == .playing {
            updatePlayerMovement()
            updateEntityMovement()
            updateBall()
            updateDepth()
            updateCamera()
            updateInteraction()
        }

        if stateTick % 60 == 0 {
            timeRemaining -= 1
            if timeRemaining <= 0 { showGameOver() }
        }

        updateHUD()
    }

    private func updatePlayerMovement() {
        playerNode?.move(input: inputVector)
    }

    private func updateEntityMovement() {
        for female in females {
            female.updateAI()
        }
        for mob in mobs {
            mob.updateAI()
        }
    }

    // Nearer animals are drawn over farther ones, and in front of or behind the willows, lamps and reeds.
    private func updateDepth() {
        let herd: [SKSpriteNode] = females + mobs
        for animal in herd + [playerNode].compactMap({ $0 }) {
            animal.zPosition = GroundDepth.zPosition(groundY: animal.position.y - animal.size.height * 0.42)
        }
        if let ball {
            ball.zPosition = GroundDepth.zPosition(groundY: ball.groundPoint.y)
        }
        guard let playerNode else { return }
        for willow in willows {
            willow.updateTransparency(around: playerNode, in: worldNode)
        }
    }

    private func updateCamera() {
        guard let player = playerNode else { return }
        cameraNode.position = clampedPosition(player.position)
    }

    // Keeps the camera inside the level so the view never shows past its edges (at `zoom`, the current one by default).
    private func clampedPosition(_ pos: CGPoint, zoom: CGFloat? = nil) -> CGPoint {
        guard let bounds = worldBounds else { return pos }
        let zoom = zoom ?? cameraNode.xScale
        let halfW = size.width * zoom / 2
        let halfH = size.height * zoom / 2
        func clamp(_ v: CGFloat, _ lo: CGFloat, _ hi: CGFloat) -> CGFloat {
            lo > hi ? (lo + hi) / 2 : min(max(v, lo), hi)
        }
        return CGPoint(
            x: clamp(pos.x, bounds.minX + halfW, bounds.maxX - halfW),
            y: clamp(pos.y, bounds.minY + halfH, bounds.maxY - halfH)
        )
    }

    // MARK: - Interaction and cutscene

    private func updateInteraction() {
        guard let interaction, let interactButton, let player = playerNode else { return }
        let feet = CGPoint(x: player.position.x, y: player.position.y - player.size.height * 0.42)
        let distance = hypot(feet.x - interaction.spot.x, feet.y - interaction.spot.y)
        if !interactButton.isShown && distance < Self.interactionReach.show {
            interactButton.show("Interact")
        } else if interactButton.isShown && distance > Self.interactionReach.hide {
            interactButton.hide()
        }
    }

    // `point` is in the view's coordinates, y down.
    func setBackButtonPosition(_ point: CGPoint) {
        backButtonViewPosition = point
    }

    override func didFinishUpdate() {
        // Over the couple's heads, the same size on screen while the camera zooms.
        if let interactButton, let interaction {
            let scale = cameraNode.xScale
            interactButton.setScale(scale)
            interactButton.position = CGPoint(x: interaction.top.x, y: interaction.top.y + (InteractionPromptNode.radius + 8) * scale)
        }
        // The camera's children are laid out in screen points from the screen's centre, whatever the zoom.
        if let backButton, let point = backButtonViewPosition {
            backButton.position = CGPoint(x: point.x - size.width / 2, y: size.height / 2 - point.y)
        }
    }

    override func touchesBegan(_ touches: Set<UITouch>, with event: UIEvent?) {
        func pressed(_ button: InteractionPromptNode?) -> Bool {
            guard let button, let parent = button.parent else { return false }
            return touches.contains { button.isHit(by: $0.location(in: parent)) }
        }
        switch state {
        case .playing where pressed(interactButton):  startCutscene()
        case .cutscene where pressed(backButton):     endCutscene()
        default:                                      return
        }
        AppHaptics.playButtonTap()
    }

    // The camera moves in on the couple and they talk; "Back" returns.
    private func startCutscene() {
        guard let interaction, let interactButton, let backButton, let player = playerNode else { return }
        state = .cutscene
        inputVector = .zero
        player.stop(facing: interaction.spot)
        physicsWorld.speed = 0
        overlayModel?.isInCutscene = true
        interactButton.hide()
        moveCamera(to: interaction.focus, zoom: Self.cutsceneZoom) { [weak self] in
            // Not if the clock ran out while the camera was on its way.
            guard let self, state == .cutscene else { return }
            backButton.show("Back")
            playDialogue()
        }
    }

    private func endCutscene() {
        guard let backButton, let player = playerNode else { return }
        backButton.hide()
        stopDialogue()
        moveCamera(to: player.position, zoom: Self.zoom) { [weak self] in
            // The clock may have run out while the camera was on its way back.
            guard let self, state == .cutscene else { return }
            // "Interact" comes back on the next tick: the player is still next to the couple.
            state = .playing
            physicsWorld.speed = 1
            overlayModel?.isInCutscene = false
        }
    }

    private func moveCamera(to target: CGPoint, zoom: CGFloat, completion: @escaping () -> Void) {
        let move = SKAction.move(to: clampedPosition(target, zoom: zoom), duration: Self.cameraMoveDuration)
        let scale = SKAction.scale(to: zoom, duration: Self.cameraMoveDuration)
        move.timingMode = .easeInEaseOut
        scale.timingMode = .easeInEaseOut
        cameraNode.run(.sequence([.group([move, scale]), .run(completion)]), withKey: "cutscene")
    }

    // Each bubble leans away from the other speaker; longer lines stay up longer.
    private func playDialogue() {
        guard let heads = interaction?.heads else { return }
        var steps: [SKAction] = [.wait(forDuration: 0.3)]
        for line in Self.coupleDialogue {
            guard let head = heads[line.speaker] else { continue }
            let otherIsLeft = heads.contains { $0.key != line.speaker && $0.value.x < head.x }
            let side: SpeechBubbleNode.Side = otherIsLeft ? .right : .left
            steps.append(.run { [weak self] in self?.say(line.text, at: head, leaning: side) })
            steps.append(.wait(forDuration: 1.1 + 0.05 * Double(line.text.count)))
            steps.append(.run { [weak self] in self?.dismissSpeechBubble() })
            steps.append(.wait(forDuration: 0.25))
        }
        run(.sequence(steps), withKey: "dialogue")
    }

    private func say(_ text: String, at head: CGPoint, leaning side: SpeechBubbleNode.Side) {
        dismissSpeechBubble()
        let bubble = SpeechBubbleNode(text: text, leaning: side)
        let scale = cameraNode.xScale               // the camera stands still while they talk
        bubble.setScale(scale)
        bubble.position = CGPoint(x: head.x, y: head.y + 3 * scale)
        worldNode.addChild(bubble)
        bubble.show()
        speechBubble = bubble
    }

    private func stopDialogue() {
        removeAction(forKey: "dialogue")
        dismissSpeechBubble()
    }

    private func dismissSpeechBubble() {
        speechBubble?.dismiss()
        speechBubble = nil
    }

    // MARK: - Beach ball

    private func setupBeach() {
        guard let levelNode, let sprite = levelNode.childNode(withName: ".//Beach Ball") as? SKSpriteNode else { return }
        ball = BallNode(replacing: sprite, in: worldNode)
        var sand: [SKSpriteNode] = []
        var waters: [SKSpriteNode] = []
        levelNode.enumerateChildNodes(withName: ".//*") { node, _ in
            if node is WaterNode, let sprite = node as? SKSpriteNode { waters.append(sprite) }
            if node.name == "Sand", let sprite = node as? SKSpriteNode { sand.append(sprite) }
        }
        beachSand = OpaqueArea(sprites: sand)
        water = OpaqueArea(sprites: waters)
    }

    private func updateBall() {
        guard let ball else { return }
        let ground = ground(at: ball.groundPoint)
        ball.update(on: ground.surface, awayFromWater: ground.awayFromWater, dt: CGFloat(fixedStep))
    }

    // What the ground is at `point` (in the world's coordinates): water, the shore next to it, the beach's sand,
    // or else grass. Near water, also the way out of it: away from the points around that are in water.
    private func ground(at point: CGPoint) -> (surface: BallNode.Surface, awayFromWater: CGVector) {
        func isWater(_ p: CGPoint) -> Bool { water?.contains(p, in: worldNode) == true }
        var away = CGVector.zero
        var waterNear = false
        for k in 0..<8 {
            let angle = CGFloat(k) * .pi / 4
            let step = CGVector(dx: cos(angle), dy: sin(angle))
            let r = BallNode.shoreMargin
            if isWater(CGPoint(x: point.x + step.dx * r, y: point.y + step.dy * r)) {
                waterNear = true
                away.dx -= step.dx
                away.dy -= step.dy
            }
        }
        if isWater(point) { return (.water, away) }
        if waterNear { return (.shore, away) }
        return (beachSand?.contains(point, in: worldNode) == true ? .sand : .grass, .zero)
    }

    // MARK: - Breeding

    private func handleBreeding(female: FemaleNode) {
        guard female.canBreed else { return }
        female.canBreed = false

        let baseBorn = Int.random(in: GameBalance.breedingBaseCount)
        let born = baseBorn * breedingBirthMultiplier

        for _ in 0..<born {
            let mob = MobNode()
            mob.position = female.position
            worldNode.addChild(mob)
            mobs.append(mob)
        }
        population += born

        let femaleCount = Int.random(in: 1...4)
        for _ in 0..<femaleCount {
            let f = FemaleNode()
            f.position = randomSpawnPosition()
            worldNode.addChild(f)
            females.append(f)
        }

        soundManager.playOneShot("breed", volume: 0.85)
        let generator = UIImpactFeedbackGenerator(style: .light)
        generator.impactOccurred()
    }

    private func randomSpawnPosition() -> CGPoint {
        guard let bounds = worldBounds else {
            // Placeholder — уточним когда будут реальные размеры уровня
            return CGPoint(
                x: CGFloat.random(in: 100...1900),
                y: CGFloat.random(in: 100...1900)
            )
        }
        // Somewhere inside the level that isn't water or a tree trunk.
        let area = bounds.insetBy(dx: 80, dy: 80)
        for _ in 0..<30 {
            let point = CGPoint(x: .random(in: area.minX...area.maxX), y: .random(in: area.minY...area.maxY))
            if physicsWorld.body(at: point) == nil { return point }
        }
        return spawnPoint(named: "femaleSpawn") ?? CGPoint(x: area.midX, y: area.midY)
    }

    // MARK: - Game over

    private func showGameOver() {
        updateTopScoreIfNeeded()
        state = .gameOver
        inputVector = .zero
        backButton?.hide()
        stopDialogue()
        overlayModel?.isGameOver = true
        overlayModel?.isPaused = false
        overlayModel?.gameOverText = "GAME OVER\nPopulation: \(population)"
        overlayModel?.topScoreText = "Top Score: \(topScore)"
        soundManager.stopAllLoops()
        soundManager.playOneShot("gameover", volume: 1.0)
    }

    private func updateTopScoreIfNeeded() {
        let current = population
        guard current > topScore else { return }
        topScore = current
        UserDefaults.standard.set(topScore, forKey: Self.topScoreDefaultsKey)
    }

    // MARK: - HUD

    private func updateHUD() {
        overlayModel?.populationText = "Population: \(population)"
        let minutes = max(0, timeRemaining) / 60
        let seconds = max(0, timeRemaining) % 60
        overlayModel?.timerText = String(format: "Time: %d:%02d", minutes, seconds)
        overlayModel?.breedingMultiplierText = "x\(breedingBirthMultiplier)"
        overlayModel?.topScoreText = "Top Score: \(topScore)"
    }

    // MARK: - Public interface (same as GenesisGameScene)

    func setInputVector(_ vector: CGVector) {
        guard state == .playing else { return }
        inputVector = vector
    }

    func pauseGameFromOverlay() {
        guard state == .playing else { return }
        state = .paused
        inputVector = .zero
        overlayModel?.isPaused = true
        soundManager.playLoop("menutheme")
    }

    func resumeGameFromOverlay() {
        guard state == .paused else { return }
        state = .playing
        inputVector = .zero
        overlayModel?.isPaused = false
        soundManager.playLoop("theme")
    }

    func restartGameFromOverlay() {
        guard state == .gameOver else { return }
        startGame(with: selectedBiome)
    }

    func setBreedingBirthMultiplier(_ value: Int) {
        breedingBirthMultiplier = min(GameBalance.maxBreedingMultiplier, max(1, value))
        overlayModel?.breedingMultiplierText = "x\(breedingBirthMultiplier)"
    }
}

// MARK: - SKPhysicsContactDelegate

extension GameSceneV2: SKPhysicsContactDelegate {
    func didBegin(_ contact: SKPhysicsContact) {
        switch ContactHandler.classify(contact) {
        case .playerFemale:
            guard let femaleNode = ContactHandler.node(in: contact, withCategory: PhysicsCategory.female) as? FemaleNode else { return }
            handleBreeding(female: femaleNode)
        case .deerBall:
            guard let ball else { return }
            let deer = contact.bodyA.categoryBitMask == PhysicsCategory.ball ? contact.bodyB : contact.bodyA
            ball.kick(at: contact.contactPoint, by: deer.velocity)
            if deer.categoryBitMask == PhysicsCategory.player {
                UIImpactFeedbackGenerator(style: .light).impactOccurred()
            }
        case .other:
            break
        }
    }
}
