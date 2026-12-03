# Source provenance

## Acquisition record

- Dataset: TU Darmstadt Database (formerly ETHZ Database), PASCAL annotated version
- PASCAL catalogue: <https://www.robots.ox.ac.uk/~vgg/projects/pascal/VOC/databases.html>
- Archive URL: <https://thor.robots.ox.ac.uk/pascal/VOC/databases/tud.tar.gz>
- Retrieved: 2026-11-14 (Asia/Shanghai)
- HTTP content length observed: 43,957,524 bytes
- Archive SHA-256: `5b9940b3e663643f2b2188120045d51396d976567d59529231167a9469294134`
- Integrity: `gzip -t` passed; 863 files extracted from the complete archive
- Source members used: matching names under `TUDarmstadt/PNGImages/sideviews-cars/`
  and `TUDarmstadt/GTMasks/sideviews-cars/`

The PASCAL catalogue identifies Bastian Leibe and Bernt Schiele as the dataset
authors, describes 50 side-view cars mirrored to 100 images, and states that the
car ground truth is supplied as pixel segmentation masks. The catalogue also
explains that the PASCAL masks were produced by thresholding the original masks.

## Usage-terms boundary

The original delivery README described the material as research-use data. The
PASCAL TU Darmstadt catalogue entry provides the public acquisition route,
authors, institution, acknowledgement, and publication, but it does not display
a separate explicit licence grant for this entry. This package therefore records
the provenance and expected academic citation without asserting broader reuse or
redistribution rights. Confirm the applicable terms before redistribution outside
the course/research setting.

## Selection and deduplication

The first 10 sample identifiers and filenames were retained exactly. Ten further
vehicle groups were selected from the same `sideviews-cars` source. Only one
primary, non-mirror member per `vehicle_group_id` was included. `-lt` mirror files
and `sml2` alternate/paired files were excluded as independent vehicles.

`car-pic121-sml` was reviewed but excluded because a person occludes the vehicle
and divides its visible silhouette. Exact included member paths and hashes are in
`provenance.csv`; reviewed duplicate and ineligible files are in
`provenance_exclusions.csv`.

## Citation

B. Leibe, A. Leonardis, and B. Schiele. “Combined object categorization and
segmentation with an implicit shape model.” Workshop on Statistical Learning in
Computer Vision, 2004.
