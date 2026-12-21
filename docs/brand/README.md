# Brand sources

The SVG files here are the sources of the PNG images in
`custom_components/voltalis/brand/`. Home Assistant only reads PNG files there, so the
SVG files live outside that folder.

| Image | Size |
|---|---|
| `icon.png` | 256 × 256 |
| `icon@2x.png` | 512 × 512 |
| `logo.png` | shortest side between 128 and 256 |
| `logo@2x.png` | shortest side between 256 and 512 |

To regenerate the icons with ImageMagick:

```bash
magick -background none -density 1152 docs/brand/icon.svg -resize 256x256 -strip PNG32:custom_components/voltalis/brand/icon.png
magick -background none -density 2304 docs/brand/icon.svg -resize 512x512 -strip PNG32:custom_components/voltalis/brand/icon@2x.png
```
