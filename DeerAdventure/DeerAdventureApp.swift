//
//  DeerAdventureApp.swift
//  DeerAdventure
//
//  Created by Vitalii Klimov on 07.02.2026.
//

import SwiftUI
import SwiftData

@main
struct DeerAdventureApp: App {
    var body: some Scene {
        WindowGroup {
            // The calendar is temporarily disabled: the app launches straight into the game.
            // To bring it back, replace GameViewV2() with ContentView().
            GameViewV2()
                .modelContainer(for: [DayValueEntry.self])
        }
    }
}
