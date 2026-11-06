# Portable generation no-op

Main explicitly accepted source-hash equivalence instead of modifying consumer admission gates. This is not a claim that the unchanged consumer commands passed.

Both exact consumer commands, in IntegStage3 and at #323 head `33c33612dcc2a0c843aa539ff48688882190a300`, returned rc 3 with final `NOT_RUN: toc.om is not the pinned converter`. The IntegStage3 default pins precede #73. #323 has separate default and runtime pins, plus a runtime exact-revision guard. Neither consumer tree was edited. No generated-file difference was observed because both commands refused before generation.

All bridge files referenced by either consumer's `om/units.sh` are byte-identical to #73 `79e8c3613a6f6f9e8eaaa9c013fc25bcb39e0538`: `src/toc.om`, `tools/bridge-seeded`, `src/freest.om`, `tools/bridge-freest`. `tools/build.sh` is also identical. Full SHA256 pairs are in `portable-hashes.json`.

The seeded wrapper checks `build/compiler.sha256`, which binds `src/toc.om` and the generated `build/bridge`; the unchanged build script compiles that unchanged source with the same pinned baseline seed. It validates each unit with the same frozen seeded compiler before executing the converter. The freestanding wrapper validates the same compiler pins and compiles unchanged `src/freest.om` per invocation. The union adds no portable-generation input. Runtime-view mode uses the same unchanged `toc.om` and seeded wrapper.

Conclusion: portable conversion behavior is unchanged from #73 for the same source inputs and pinned compilers. This closes the Main-authorized no-op proof; it does not waive or rewrite consumer converter/revision gates.
