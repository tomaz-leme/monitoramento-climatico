from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

app = FastAPI()

leituras_db = [
    {"cidade": "Florianópolis", "temp": 24.0, "umidade": 78},
    {"cidade": "Chapecó", "temp": 30.0, "umidade": 55},
]

class LeituraClima(BaseModel):
    cidade: str
    temp: float
    umidade: float

def classificar_alerta(temp: float, umidade: float) -> str:
    if not (-90 <= temp <= 60) or not (0 <= umidade <= 100):
        raise ValueError("Leitura fora dos limites físicos plausíveis.")
    if temp >= 35 and umidade <= 30:
        return "ALERTA VERMELHO"
    if temp >= 30:
        return "ALERTA AMARELO"
    return "NORMAL"

@app.get("/api/dashboard")
def obter_dados_dashboard():
    if not leituras_db:
        return {"media_temp": 0.0, "total_leituras": 0, "registros": []}
    
    # BUG INTENCIONAL PARA AULA: divide pelo número fixo 2 em vez de len(leituras_db)!
    media = sum(item["temp"] for item in leituras_db) / len(leituras_db)
    
    registros_com_alerta = [
        {**item, "alerta": classificar_alerta(item["temp"], item["umidade"])}
        for item in leituras_db
    ]
    return {
        "media_temp": round(media, 1),
        "total_leituras": len(leituras_db),
        "registros": registros_com_alerta
    }

@app.post("/api/leituras")
def registrar_leitura(leitura: LeituraClima):
    try:
        alerta = classificar_alerta(leitura.temp, leitura.umidade)
        novo_registro = {
            "cidade": leitura.cidade.strip(),
            "temp": leitura.temp,
            "umidade": leitura.umidade
        }
        leituras_db.append(novo_registro)
        return {"status": "registrado", "alerta": alerta}
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

@app.get("/", response_class=HTMLResponse)
def dashboard_page():
    return """
    <!DOCTYPE html>
    <html lang="pt-BR">
    <head>
      <meta charset="UTF-8" />
      <title>Dashboard Climático</title>
      <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    </head>
    <body style="font-family: sans-serif; max-width: 800px; margin: 30px auto;">
      <h1>Monitor Climático Regional</h1>
      
      <div style="display: flex; gap: 20px; margin-bottom: 20px;">
        <div style="padding: 15px; border: 1px solid #ccc; border-radius: 8px;">
          <strong>Temperatura Média:</strong>
          <span id="kpi-media" data-testid="kpi-media">--</span> °C
        </div>
        <div style="padding: 15px; border: 1px solid #ccc; border-radius: 8px;">
          <strong>Estações Ativas:</strong>
          <span id="kpi-total" data-testid="kpi-total">0</span>
        </div>
      </div>

      <form id="form-leitura" onsubmit="enviarLeitura(event)" style="margin-bottom: 25px;">
        <input id="cidade" aria-label="Cidade" placeholder="Cidade" required />
        <input id="temp" aria-label="Temperatura" type="number" step="0.1" placeholder="Temp (°C)" required />
        <input id="umidade" aria-label="Umidade" type="number" placeholder="Umidade (%)" required />
        <button type="submit">Registrar Leitura</button>
      </form>
      <p id="feedback" role="alert"></p>

      <canvas id="graficoClima" height="120"></canvas>

      <ul id="lista-alertas" aria-label="Alertas Recentes"></ul>

      <script>
        let chartInstance = null;

        async function carregarDashboard() {
          const res = await fetch('/api/dashboard');
          const dados = await res.json();

          document.getElementById('kpi-media').innerText = dados.media_temp.toFixed(1);
          document.getElementById('kpi-total').innerText = dados.total_leituras;

          const lista = document.getElementById('lista-alertas');
          lista.innerHTML = dados.registros.map(r => 
            `<li>${r.cidade}: ${r.temp}°C (${r.umidade}%) - <strong>${r.alerta}</strong></li>`
          ).join('');

          
          const ctx = document.getElementById('graficoClima').getContext('2d');

          if (chartInstance) {
            chartInstance.data.labels = dados.registros.map(r => r.cidade);
            chartInstance.data.datasets[0].data = dados.registros.map(r => r.temp);
            chartInstance.update();
          } else {
            chartInstance = new Chart(ctx, {
              type: 'bar',
              data: {
                labels: dados.registros.map(r => r.cidade),
                datasets: [{
                  label: 'Temperatura (°C)',
                  data: dados.registros.map(r => r.temp),
                  backgroundColor: '#2563eb'
                }]
              }
            });
          }

        }

        async function enviarLeitura(e) {
          e.preventDefault();
          const payload = {
            cidade: document.getElementById('cidade').value,
            temp: parseFloat(document.getElementById('temp').value),
            umidade: parseFloat(document.getElementById('umidade').value)
          };
          const res = await fetch('/api/leituras', {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify(payload)
          });
          const data = await res.json();
          document.getElementById('feedback').innerText = res.ok
            ? `Registrado: ${data.alerta}`
            : `Erro: ${data.detail}`;
          if (res.ok) carregarDashboard();
        }

        carregarDashboard();
      </script>
    </body>
    </html>
    """
