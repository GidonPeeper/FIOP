# Files from other projects

These files are copied into the app so it loads nothing from other sites.

| File | From | Licence | Text |
|---|---|---|---|
| `chart.umd.min.js` | [Chart.js](https://www.chartjs.org) 4.6.1 | MIT | [LICENSE-chartjs.txt](LICENSE-chartjs.txt) |
| `inter-*.woff2` | [Inter](https://rsms.me/inter/) by Rasmus Andersson, the subsets Google Fonts serves (v20) | SIL Open Font License 1.1 | [LICENSE-inter.txt](LICENSE-inter.txt) |

Both licences ask that their text travels with the files: keep the two
`LICENSE-*.txt` files next to them. The Python packages the app uses are
listed in [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md).

To update Chart.js: replace the file with the new `dist/chart.umd.min.js` from
the Chart.js release, check every chart in the app, and change the version
here and in `desktop/notices.py`.
