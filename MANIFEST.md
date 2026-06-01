# VAA-LLM Standalone Files

The standalone implementation for `VAA-LLM` is:

- `vaa_llm/`
- `run_demo.py`
- `run_cityflow_experiment.py`
- `README.md`
- `requirements.txt`
- `.env.example`

Main entry:

```bash
python outputcode/run_demo.py --steps 16
```

This implementation is simulator-neutral. It reads model credentials only from environment variables.
