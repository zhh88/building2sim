# b2s-plan-ocr

Independent T11 **first slice**. It vectorises enclosed room regions from a
clean raster floor-plan image:

- dark strokes are thresholded into walls (Otsu inverse threshold);
- connected non-wall components not touching the image border and above the
  minimum area become room polygons;
- pixel coordinates become metres using an explicit `--pixels-per-meter`;
- optional `--model-out` writes a single-storey `BuildingModel` with no doors
  or vertical connections (the topology gate will therefore reject multi-room
  unconnected output until doors are provided).

```bash
b2s-plan-ocr --image plan.png --out plan2d.json --pixels-per-meter 100 \
  --model-out plan_model.json
```

An already-vectorised `--json` mode is retained. This version performs **no
text OCR**, room naming/semantic recognition, door/window/stair/elevator
detection, or multi-storey assembly. Names are automatic region numbers; scale
is not inferred and must be supplied. Output must be manually checked and is
not suitable for fire-safety decisions.
