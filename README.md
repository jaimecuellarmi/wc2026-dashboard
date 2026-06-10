# Mundial 2026 — Dashboard de apoyo a apuestas

Dashboard en Streamlit para analizar las 48 selecciones del Mundial 2026, pensado
como apoyo a decisiones de apuestas. Combina ranking FIFA, valor de plantel,
forma reciente, fuerza de grupo e histórico de Mundiales.

## Vistas
- **Comparador de selecciones** — métricas lado a lado.
- **Análisis por grupo** — fuerza relativa de los 12 grupos.
- **Ranking de selecciones** — tabla ordenable + dispersión valor vs forma.
- **Buscador de jugadores** — filtros por selección, posición, liga, valor.
- **Goleadores** — goles de club, per90 y minutos.

## Datos (`wc2026_players.csv`, `wc2026_countries.csv`)
- **Ranking FIFA** (1 abr 2026) y **sorteo de grupos** — estáticos.
- **Valor de mercado** por jugador y plantel — Transfermarkt (validado).
- **Stats de club** (goles, minutos) — FBref vía `soccerdata`.
- **Forma reciente** (últimos 10 internacionales) — `martj42/international_results`.
- **Histórico de Mundial** (participaciones, títulos, mejor resultado) — hasta 2022.

> Nota: selecciones con jugadores en ligas no cubiertas (Irán, Qatar, etc.) tienen
> stats de club incompletos; para esas conviene usar ranking + valor + forma. El
> dashboard lo señala automáticamente.

## Correr local
```bash
pip install -r requirements.txt
streamlit run app.py
```
Los dos CSV deben estar en la misma carpeta que `app.py`.

## Refrescar datos
Los CSV se generan con los scripts del pipeline (Wikipedia + FBref + Transfermarkt
+ resultados internacionales). Ese pipeline usa `soccerdata`/`seleniumbase` y se
corre **localmente** (no en la nube). Tras regenerar los CSV, se vuelve a desplegar.
