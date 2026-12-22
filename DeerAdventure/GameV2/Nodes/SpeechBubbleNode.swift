import SpriteKit

// A comic speech bubble: white, outlined, with a tail down to whoever speaks.
// The tail's tip is the node's origin. The bubble leans to `side`, away from the other speaker.
// Sizes are screen points, as in InteractionPromptNode: the scene sets its scale to the camera's.
final class SpeechBubbleNode: SKNode {

    enum Side { case left, right }

    private static let ink = UIColor(white: 0.13, alpha: 1)
    private static let padding = CGSize(width: 11, height: 7)
    private static let cornerRadius: CGFloat = 13
    private static let tailHeight: CGFloat = 11
    private static let tailWidth: CGFloat = 11
    private static let maxTextWidth: CGFloat = 190    // longer lines wrap

    private static let font: UIFont = {
        let base = UIFont.systemFont(ofSize: 15, weight: .bold)
        return UIFont(descriptor: base.fontDescriptor.withDesign(.rounded) ?? base.fontDescriptor, size: 15)
    }()

    private let content = SKNode()                    // scaled when it pops in, apart from the camera's scale

    init(text: String, leaning side: Side) {
        super.init()
        zPosition = 1000                              // over tree crowns (500) and everything on the ground
        alpha = 0
        addChild(content)

        let style = NSMutableParagraphStyle()
        style.alignment = .center
        let label = SKLabelNode()
        label.numberOfLines = 0
        label.preferredMaxLayoutWidth = Self.maxTextWidth
        label.attributedText = NSAttributedString(string: text, attributes: [
            .font: Self.font, .foregroundColor: Self.ink, .paragraphStyle: style,
        ])
        label.horizontalAlignmentMode = .center
        label.verticalAlignmentMode = .center

        // The body sits over the tail, a quarter of its width toward `side`.
        let lean: CGFloat = side == .left ? -1 : 1
        let width = max(label.frame.width + Self.padding.width * 2, Self.cornerRadius * 2 + Self.tailWidth + 12)
        let height = label.frame.height + Self.padding.height * 2
        let body = CGRect(x: -width / 2 + lean * width / 4, y: Self.tailHeight, width: width, height: height)
        let path = Self.path(body: body, lean: lean)

        let shadow = SKShapeNode(path: path)
        shadow.fillColor = UIColor.black.withAlphaComponent(0.25)
        shadow.strokeColor = .clear
        shadow.position = CGPoint(x: 1, y: -1.5)
        content.addChild(shadow)

        let bubble = SKShapeNode(path: path)
        bubble.fillColor = .white
        bubble.strokeColor = Self.ink
        bubble.lineWidth = 2
        bubble.lineJoin = .round
        content.addChild(bubble)

        label.position = CGPoint(x: body.midX, y: body.midY)
        content.addChild(label)
    }

    required init?(coder: NSCoder) {
        fatalError("init(coder:) has not been implemented")
    }

    // The rounded body and its tail as one outline, so no line crosses where they meet.
    private static func path(body: CGRect, lean: CGFloat) -> CGPath {
        let r = cornerRadius
        // The tail leaves the bottom edge a little toward the body's middle, so it slants to the tip.
        let baseX = min(max(lean * 6, body.minX + r + tailWidth / 2), body.maxX - r - tailWidth / 2)
        let path = CGMutablePath()
        path.move(to: CGPoint(x: baseX + tailWidth / 2, y: body.minY))
        path.addArc(tangent1End: CGPoint(x: body.maxX, y: body.minY), tangent2End: CGPoint(x: body.maxX, y: body.maxY), radius: r)
        path.addArc(tangent1End: CGPoint(x: body.maxX, y: body.maxY), tangent2End: CGPoint(x: body.minX, y: body.maxY), radius: r)
        path.addArc(tangent1End: CGPoint(x: body.minX, y: body.maxY), tangent2End: CGPoint(x: body.minX, y: body.minY), radius: r)
        path.addArc(tangent1End: CGPoint(x: body.minX, y: body.minY), tangent2End: CGPoint(x: body.maxX, y: body.minY), radius: r)
        path.addLine(to: CGPoint(x: baseX - tailWidth / 2, y: body.minY))
        path.addLine(to: .zero)
        path.closeSubpath()
        return path
    }

    // Pops out of the speaker's head.
    func show() {
        content.setScale(0.6)
        let pop = SKAction.scale(to: 1, duration: 0.22)
        pop.timingMode = .easeOut
        content.run(pop)
        run(.fadeIn(withDuration: 0.18))
    }

    func dismiss() {
        removeAllActions()
        run(.sequence([.fadeOut(withDuration: 0.15), .removeFromParent()]))
    }
}
