# Google Flow stage

Google Flow is included as an optional visual-generation stage for Fact.xGalaxy.

1. Build a short project and open storyboard.md.
2. For each storyboard scene, write a separate Google Flow prompt using the scene visual, duration, and 9:16 framing.
3. In Flow, generate each shot separately. Keep the same character or visual reference and style across shots.
4. Do not ask Flow to render captions, logos, or scientific labels; add reviewed captions in the editor.
5. Export the clips and assemble them with the approved voiceover and captions.
6. Review the finished video and all sources before publishing.

Important limitation: this repository cannot directly start jobs inside Google Flow. Google Flow does not provide a public developer API, so this is a human-in-the-loop stage using the Flow app and the user's own available account credits. Do not use unofficial account-cookie or browser-session automation.

The existing GitHub Actions renderer remains available as a fallback when Flow is not used. Flow generation may have account limits or require a paid plan; check the current Flow interface before relying on it.
