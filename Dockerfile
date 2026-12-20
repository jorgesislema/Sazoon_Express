# Sazon Express en Hugging Face Space (Docker, cpu-basic gratuito).
# Dos procesos por start.sh: el agente (con la misma semilla de siempre,
# asi la direccion agent1q... no cambia) y la pantalla Streamlit en 7860.
# Sin secretos en la imagen: van solo como Secrets/Variables del Space.
FROM python:3.11-slim

RUN useradd --create-home --uid 1000 user
WORKDIR /home/user/app

COPY requirements.txt ./requirements.txt
RUN pip install --no-cache-dir -r requirements.txt

COPY --chown=user:user src/ ./src/
COPY --chown=user:user agent/ ./agent/
COPY --chown=user:user app.py ./app.py
COPY --chown=user:user assets/ ./assets/
COPY --chown=user:user data/raw/*.json ./data/raw/
COPY --chown=user:user start.sh ./start.sh

USER user
EXPOSE 7860
CMD ["bash", "start.sh"]
