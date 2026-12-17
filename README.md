# Queen's Domain – BCD 0.1.1009 CPU experiment

Modified 2026-12-17. Unofficial test. Includes work from BCD by thebcd69 (https://github.com/thebcd69/bcd-games).
Based on the [1009 release](https://github.com/thebcd69/bcd-games/releases/tag/v0.1.1009) and the build recipes at b86e1073c5177d3ac2558921c5dbcab0e715bf99. Original notices and licensing terms are included. No game, save data, Apple credentials or device information.

The only change to Wine is an opt-in next-address hint in the anonymous small read/write allocation path for QueensDomain-Win64-Shipping.exe. The existing view tree and no-replacement allocator still decide whether a candidate is usable. A failed candidate and every 2048 consecutive successful hints use Wine's regular search. There is no executable allocation change. Performance on a physical device is unverified.

Set `env.MADEIRA_QD_VA_HINT = 1` in this game's settings to opt in on next launch. Remove the setting or set it to 0 and restart to compare with the original policy. Check for nonzero fast counts on [qd-va] lines. Do not count menus, background time or frame interpolation as gameplay performance.

The workflow builds Wine, FEX and DXMT on standard macOS runners and links the Debug iPhoneOS host. It uses pinned public sources, the upstream workflow at a checked digest and official resources. Outputs are the host, its ad-hoc resource seal and an integrity report. To reconstruct a test IPA, replace only Payload/Madeira.app/Madeira and Payload/Madeira.app/_CodeSignature/CodeResources in the SHA-256 checked official BCD.ipa, preserving ZIP modes. The ad-hoc metadata does not grant a provisioning profile. No deployment runs.
