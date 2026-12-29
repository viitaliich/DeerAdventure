import SpriteKit

enum ContactType {
    case playerFemale
    case deerBall           // the player, a doe or a fawn ran into the ball
    case other
}

struct ContactHandler {
    static func classify(_ contact: SKPhysicsContact) -> ContactType {
        let masks = contact.bodyA.categoryBitMask | contact.bodyB.categoryBitMask
        if masks == PhysicsCategory.player | PhysicsCategory.female {
            return .playerFemale
        }
        let deer = PhysicsCategory.player | PhysicsCategory.female | PhysicsCategory.mob
        if masks & PhysicsCategory.ball != 0 && masks & deer != 0 {
            return .deerBall
        }
        return .other
    }

    static func node(in contact: SKPhysicsContact, withCategory category: UInt32) -> SKNode? {
        if contact.bodyA.categoryBitMask == category { return contact.bodyA.node }
        if contact.bodyB.categoryBitMask == category { return contact.bodyB.node }
        return nil
    }
}
