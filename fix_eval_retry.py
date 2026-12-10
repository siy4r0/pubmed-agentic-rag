p = "evaluation.py"
s = open(p, encoding="utf-8-sig").read()

helper = """
def _gen_with_retry(client, model, contents, config, retries=3):
    import time
    for i in range(1, retries + 1):
        try:
            return client.models.generate_content(model=model, contents=contents, config=config)
        except Exception:
            if i == retries:
                raise
            time.sleep(1.5 * i)
"""

if "def _gen_with_retry" not in s:
    s = s.replace("class BaselineEvaluator:", helper + "\n\nclass BaselineEvaluator:", 1)

s = s.replace("self.client.models.generate_content(", "_gen_with_retry(self.client, ")
s = s.replace(
    '_gen_with_retry(self.client, \n            model=settings.gemini_model,',
    '_gen_with_retry(self.client, settings.gemini_model,'
)

open(p, "w", encoding="utf-8-sig").write(s)
print("Retry eklendi.")
