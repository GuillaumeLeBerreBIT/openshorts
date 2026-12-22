# Third-party notices

OpenShorts copyright (c) 2024 OpenShorts. See [LICENSE](../../LICENSE) and [NOTICE](../../NOTICE). The [commercial license](../../cloud/LICENSE) covers cloud separately. Billing stays disabled. No MoneyPrinterTurbo code, music or assets were added. Existing font notices include Archivo Black and Montserrat OFL files. Recheck all fonts including Anton and Noto Serif, model weights, Ultralytics, Remotion, FFmpeg builds and transitive dependencies before redistribution or commercial use. This personal build does not establish commercial clearance.

## Gameplay text recognition

The personal Docker image installs [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) and English [trained data](https://github.com/tesseract-ocr/tessdata) through the distribution packages `tesseract-ocr` and `tesseract-ocr-eng`. See the upstream Apache 2.0 licences and the Debian copyright notices under `/usr/share/doc/` in the image. No gameplay, creator footage or game assets are bundled with the source.

## Local runtime

The studio image retains the root license and notice and the separate license in `cloud/`. The upstream engine imports helpers including queue_mode, scopes and owner_cache. The commercial license allows personal or internal self-hosting under its terms. Review its restrictions before distributing this image or offering access to other people.

| Component | Use and provenance |
|---|---|
| [OpenShorts](https://github.com/mutonby/openshorts) | Existing queue, media validation, transcription, selection, editing, rendering, UI components and fonts. See the licenses above. |
| [Faster Whisper](https://github.com/SYSTRAN/faster-whisper), [base weights](https://huggingface.co/Systran/faster-whisper-base) and [small.en weights](https://huggingface.co/Systran/faster-whisper-small.en) | Local speech recognition and English caption verification. The launcher checks the model files against [the manifest](../../bin/clipforge-models.sha256). |
| [Ultralytics](https://www.ultralytics.com/license) YOLOv8n | Detection for framing, with weights sourced from the Ultralytics assets release. Review its AGPL and enterprise terms before sharing. |
| [Ollama](https://github.com/ollama/ollama) and [Gemma 3](https://ollama.com/library/gemma3) | Local inference with open weights under the [Gemma Terms of Use](https://ai.google.dev/gemma/terms). |
| [Qwen2.5 3B](https://ollama.com/library/qwen2.5:3b) and [Qwen3 8B](https://ollama.com/library/qwen3:8b) | Comparison models only. The 3B model has separate Qwen research terms. Model weights are not part of this repository. |
| [yt-dlp](https://github.com/yt-dlp/yt-dlp), [EJS](https://github.com/yt-dlp/ejs) and [Deno](https://github.com/denoland/deno) | Optional single-video YouTube import. The CPU lock and Dockerfile pin these dependencies. |
| [FFmpeg](https://ffmpeg.org/legal.html) and [PyAV](https://github.com/PyAV-Org/PyAV) | Decoding, normalisation, compositing and encoding. Codec and build options affect distribution obligations. |

See the [Dockerfile](../../Dockerfile), [Compose file](../../compose.clipforge.yaml) and [dashboard lockfile](../../dashboard/package-lock.json) for build inputs. Users supply their own authorised media.
