"""Локальная LLM выбирает одно действие из допустимых на текущем шаге."""

from functools import lru_cache
from pathlib import Path
from string import ascii_uppercase
from urllib.request import urlretrieve
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
SOURCE = ("https://huggingface.co/xiaoyao9184/Qwen3-0.6B-onnx-genai/resolve/"
          "dfaa6540d16eb3e12eeac660ac80cf69cd5e282d/cpu_and_mobile/cpu-int4-rtn-block-32/")
FILES = ["genai_config.json", "model.onnx", "model.onnx.data",
         "tokenizer.json", "tokenizer_config.json", "chat_template.jinja"]


def model_dir():
    for parent in (ROOT, ROOT.parent / "HW03_Unit_Test_Agents"):
        folder = parent / "qwen3"
        if all((folder / f).is_file() for f in FILES):
            return folder
        archive = parent / "qwen3.zip"
        if archive.exists():
            with ZipFile(archive) as z:
                for f in FILES:
                    z.extract("qwen3/" + f, parent)
            return folder
    raise FileNotFoundError("Нет весов Qwen. Запустите python planner.py или выберите режим без LLM.")


@lru_cache(maxsize=1)
def load():
    import onnxruntime_genai as og

    model = og.Model(str(model_dir()))
    return model, og.Tokenizer(model)


def choose(options, history):
    """Ограничиваем декодирование буквами. Ответ не может содержать исполняемый код."""
    import onnxruntime_genai as og

    model, tokenizer = load()
    labels = ascii_uppercase[:len(options)]
    choices = "\n".join(f"{letter}. {desc}" for letter, desc in zip(labels, options))
    prompt = (
        "<|im_start|>system\nYou audit ML data leakage. Choose one next experiment. "
        "Check for target proxies and validation bias. Answer one letter.<|im_end|>\n"
        "<|im_start|>user\nMeasured ROC AUC: " + ", ".join(history) +
        "\nNext action?\n" + choices + "<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n"
    )
    tokens = tokenizer.encode(prompt)
    params = og.GeneratorParams(model)
    params.set_search_options(max_length=len(tokens) + 2, do_sample=False)
    gen = og.Generator(model, params)
    gen.append_tokens(tokens)
    ids = [tokenizer.encode(c)[0] for c in labels]
    logits = gen.get_logits().reshape(-1)[ids]
    return int(logits.argmax())


if __name__ == "__main__":
    try:
        folder = model_dir()
    except FileNotFoundError:
        folder = ROOT / "qwen3"
        folder.mkdir(exist_ok=True)
        for file in FILES:
            dest = folder / file
            if not dest.is_file():
                print("Загрузка", file, flush=True)
                tmp = dest.with_suffix(dest.suffix + ".part")
                urlretrieve(SOURCE + file, tmp)
                tmp.replace(dest)
    load()
    print("Qwen3 готова к работе", folder)
