import SpriteKit

// A button in the scene: an outlined circle with a word to its right. "Interact" over the couple, "Back" in the cutscene.
// Sizes are screen points: on the map the scene keeps its scale equal to the camera's, so zooming doesn't resize it;
// a child of the camera needs nothing, it is already fixed on screen.
final class InteractionPromptNode: SKNode {

    static let radius: CGFloat = 11
    private static let hitInset: CGFloat = -14       // a finger is bigger than the circle

    private let content = SKNode()                   // scaled when it pops in, apart from the camera's scale
    private let label = SKLabelNode()
    private let labelShadow = SKLabelNode()

    private(set) var isShown = false

    override init() {
        super.init()
        zPosition = 1000                              // over tree crowns (500) and everything on the ground
        alpha = 0
        addChild(content)

        let shadow = Self.circle(color: UIColor.black.withAlphaComponent(0.3))
        shadow.position = CGPoint(x: 0.6, y: -1.2)
        content.addChild(shadow)
        content.addChild(Self.circle(color: .white))

        for (node, offset) in [(labelShadow, CGPoint(x: 0.6, y: -1.2)), (label, .zero)] {
            node.horizontalAlignmentMode = .left
            node.verticalAlignmentMode = .center
            node.position = CGPoint(x: Self.radius + 7 + offset.x, y: offset.y)
            content.addChild(node)
        }
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    private static func circle(color: UIColor) -> SKShapeNode {
        let node = SKShapeNode(circleOfRadius: radius)
        node.strokeColor = color
        node.fillColor = .clear
        node.lineWidth = 2.5
        return node
    }

    private static let font: UIFont = {
        let base = UIFont.systemFont(ofSize: 16, weight: .semibold)
        return UIFont(descriptor: base.fontDescriptor.withDesign(.rounded) ?? base.fontDescriptor, size: 16)
    }()

    func show(_ text: String) {
        for (node, color) in [(label, UIColor.white), (labelShadow, UIColor.black.withAlphaComponent(0.35))] {
            node.attributedText = NSAttributedString(string: text, attributes: [.font: Self.font, .foregroundColor: color])
        }
        isShown = true
        removeAction(forKey: "fade")
        content.setScale(0.6)
        let pop = SKAction.scale(to: 1, duration: 0.22)
        pop.timingMode = .easeOut
        content.run(pop)
        run(.fadeIn(withDuration: 0.18), withKey: "fade")
    }

    func hide() {
        guard isShown else { return }
        isShown = false
        removeAction(forKey: "fade")
        run(.fadeOut(withDuration: 0.15), withKey: "fade")
    }

    // `point` is in the parent's coordinates.
    func isHit(by point: CGPoint) -> Bool {
        guard isShown, let parent else { return false }
        let frame = content.calculateAccumulatedFrame()
        let area = frame.insetBy(dx: Self.hitInset, dy: Self.hitInset)
        return area.contains(convert(point, from: parent))
    }
}
