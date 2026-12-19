# Attribution and research materials

William Oliveira maintains Pet Health Assistant. The [MIT license](LICENSE) covers the project’s software and accompanying documentation. Use [CITATION.cff](CITATION.cff) to cite the project and identify the revision you used.

## Study archive

The [scheduling archive](results/business-logic-placement/README.md) contains synthetic clinic records, prompts, tool traces, model responses and review labels. The pet names come from the author’s household. The dates, medical histories, appointments and rules are fictional. The archive preserves errors and contradictions so readers can examine the scoring decisions. Treat the responses as experimental observations. They provide no veterinary guidance.

The hosted runs used Gemini 3.5 Flash-Lite through the [Gemini API](https://ai.google.dev/gemini-api/terms). Local runs used [Qwen 3.5 9B](https://huggingface.co/Qwen/Qwen3.5-9B) and [Qwen 3.8 27B](https://huggingface.co/Qwen/Qwen3.8-27B) through [Ollama](https://ollama.com/). The [environment notes](docs/environment.md) identify the local artifacts. The [methodology](docs/methodology.md) explains how one AI reviewer scored distinct replies.

## Reusing recorded replies

The [Gemini API Additional Terms](https://ai.google.dev/gemini-api/terms#use-generated) effective March 23, 2026 state that Google claims no ownership of generated content. Users remain responsible for how they share replies, including any required attribution. The archive has no dedicated citation metadata field. A missing field cannot establish whether the original API response carried attribution. Check the original response if a passage needs a source.

The two Qwen model cards linked above list Apache 2.0 for the models. This archive contains their replies. The model license alone does not establish rights to every passage a model generates. Keep the provider, model identifier and study context with quoted replies.

## Third-party materials

This repository includes no model weights, downloaded embedding models or dependency source distributions. Third-party software, models and services retain their respective licenses and terms. The project license grants only rights the contributors can grant. Review the applicable provider terms and any attribution requirements when reusing generated material.
