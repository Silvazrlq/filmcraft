# Isolamento de voz

`isolation.isolar_voz(origem, destino)` recebe WAV PCM16 mono ou estéreo e grava WAV PCM16 mono a 16 kHz, com a duração preservada à resolução de uma amostra. Demucs `htdemucs` separa a voz; o processamento força CPU para funcionar em AMD sem ROCm.

Por segurança de memória, entradas acima de 10 minutos ou 128 MiB são rejeitadas antes da leitura dos frames. A inferência limita Torch a duas threads.

O orquestrador deve executar isolamento antes do Whisper large-v3 acelerado e da limpeza do texto. A função propaga falhas para o orquestrador decidir usar o áudio original. Ela nunca troca de entrada silenciosamente. Isolamento reduz música e outros sons, mas não remove todo ruído nem garante transcrição perfeita.

Instale as dependências no ambiente isolado do worker com `python -m pip install -r requirements-isolation.txt`. O primeiro uso de `htdemucs` pode baixar os pesos do modelo se ainda não estiverem em cache. Não é necessário instalar FFmpeg para esta etapa.

Execute a separação como processo isolado quando o orquestrador precisar liberar PyTorch antes do Whisper:

```sh
python3 isolation.py entrada.wav voz.wav
```

Sucesso retorna código `0` sem saída. Falha retorna código diferente de zero e escreve somente o tipo do erro em `stderr`, sem traceback, amostras ou texto reconhecido. `SIGTERM` encerra com código `143` depois de desenrolar a chamada Python para limpar o arquivo temporário; o processo pai deve aguardar o filho e então sair do próprio escopo temporário antes de iniciar Whisper. Assim o processo Demucs termina e libera seu runtime.

```python
from pathlib import Path
from isolation import isolar_voz

voz = isolar_voz(Path("entrada.wav"), Path("voz.wav"))
```

Entradas inválidas geram `ValueError`; falhas de carregamento ou execução do Demucs geram `RuntimeError`; falhas de arquivo preservam os erros de I/O. A saída é escrita em arquivo temporário e renomeada ao concluir.

Os testes unitários usam um runtime falso para conferir formato WAV, canais, duração, amostras finitas e propagação de erro. Eles não carregam pesos nem comprovam qualidade de separação ou uso real de hardware.

## Validação real

Em 2026-10-14, executei Demucs real em `voice-worker/.venv` com Python 3.12.3, `torch`/`torchaudio` 2.5.1+cpu, Demucs 4.0.1, NumPy 2.2.6 e SciPy 1.15.3. `pip check` não encontrou dependências quebradas. O checkpoint `htdemucs` foi baixado (80,2 MB; SHA-256 `8726e21a993978c7ba086d3872e7608d7d5bfca646ca4aca459ffda844faa8b4`).

Usei os primeiros 4 s de `diagnostico/amostra-pt-sintetica.wav`, convertidos de mono para estéreo PCM16 a 22.050 Hz. `isolar_voz` gerou `/tmp/filmcraft-isolation-validation/vocals-4s-16k.wav`: mono PCM16 a 16 kHz, 64.000 frames, duração 4,000 s, amostras finitas e pico 25.328. SHA-256 da entrada de validação: `522bc7b6f99ca6bdf11dc2d5ff11aa458094a1314b9258b2b7dd495e1344f245`; saída: `51a53589194853ed7b83aa8fef2f48f802d595cfcf64df2e9d880bac101c01e0`.

A chamada levou 25,611 s incluindo download frio do modelo. `/usr/bin/time -v` mediu 29,31 s para o processo completo, pico RSS 1.247.368 KiB e 93% de um CPU. Torch informou 2 threads e `cuda_available=False`; o caminho de inferência usou CPU. Após a execução havia 5,2 GiB de memória disponível e 16 GiB de disco livre. Esta verificação prova execução e formato/duração da saída; não mede qualidade perceptual nem valida transcrição ASR.

Também executei `diagnostico/bbhjmelhor-teste-15s.wav` sem ASR. A saída `/tmp/filmcraft-isolation-validation/bbhjmelhor-vocals-16k.wav` tem 240.000 frames, duração 15,000 s, mono PCM16/16 kHz e amostras finitas (pico 28.751; RMS 1.738,32). A função levou 23,267 s; o processo levou 25,10 s, pico RSS 1.429.384 KiB e 172% de CPU. Torch manteve 2 threads e CUDA ficou indisponível; não houve swap. SHA-256 da entrada: `04b0b616c3c457db275ceab551f27a28f5b2443629a5ba5f423906856f746cca`; saída: `c6405a1c798b243adc8300a8920d8557d0123b9510b6ac641d22a8537c763141`.
