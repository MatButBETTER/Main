# Aim Helper

Client-side Fabric mod for Minecraft Java 26.3. While a bow is being drawn, it shows:

- A solid red dot at the predicted first collision point of the arrow currently aimed by the player, with block and pickable-entity hitboxes checked.
- A red hollow ring for the lead direction to the living entity nearest the crosshair, when that entity is within 24 degrees and has an unobstructed line of sight.

The preview steps an arrow forward with the Minecraft 26.3 bow draw curve, arrow launch speed and origin, air/water drag, gravity, vanilla block clipping, age-based entity hitbox expansion, and client-observed target velocity. The impact path follows fluid transitions; the lead solver approximates drag using the launch medium, so entering or leaving water can reduce lead accuracy. Server latency, target acceleration, random arrow inaccuracy, and modded projectile physics can also change the outcome. The lead ring is hidden if the solver cannot find a plausible intercept at the current draw strength.

## Build

Use JDK 25, then run `./gradlew build` from this directory. The distributable mod JAR is written to `build/libs/aimhelper-1.0.0.jar`. Install it in the `mods` folder of a Fabric 26.3 client together with Fabric Loader and Fabric API.
