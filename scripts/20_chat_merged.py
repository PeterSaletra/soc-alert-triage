"""Talk to a local merged GGUF using the original Llama chat template."""

import argparse
from pathlib import Path

import torch

from socalert.triage_llm import EOT, MERGED_DIR, load_merged_model


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", type=Path, default=MERGED_DIR / "Llama-3.2-1B-Instruct-SOC-r8-f16.gguf")
    parser.add_argument("--max-new-tokens", type=int, default=128)
    args = parser.parse_args()
    if args.max_new_tokens < 1:
        parser.error("--max-new-tokens must be positive")
    model, tokenizer = load_merged_model(args.model)
    system = {
        "role": "system",
        "content": "You are a helpful assistant. Explain only supported facts and state uncertainty.",
    }
    history = [system]
    print("Chat lokalny. /reset — wyczyść rozmowę, /exit — zakończ.", flush=True)
    print("Tryb swobodnej generacji. Klasyfikację SOC wykonuje osobna funkcja predict().", flush=True)
    while True:
        try:
            message = input("\nTy: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if message == "/exit":
            break
        if message == "/reset":
            history = [system]
            continue
        if not message:
            continue
        history.append({"role": "user", "content": message})
        ids = tokenizer.apply_chat_template(history, tokenize=True, add_generation_prompt=True,
                                            return_tensors="pt").to(model.device)
        if ids.shape[1] + args.max_new_tokens > model.config.max_position_embeddings:
            history.pop()
            print("Przekroczono kontekst modelu. Użyj /reset lub skróć wiadomość.")
            continue
        with torch.inference_mode():
            generated = model.generate(
                input_ids=ids, attention_mask=torch.ones_like(ids),
                max_new_tokens=args.max_new_tokens, do_sample=False, use_cache=True,
                eos_token_id=[EOT, 128001], pad_token_id=EOT,
            )
        answer = tokenizer.decode(generated[0, ids.shape[1]:].tolist(), skip_special_tokens=True).strip()
        print(f"Llama: {answer}", flush=True)
        history.append({"role": "assistant", "content": answer})


if __name__ == "__main__":
    main()
