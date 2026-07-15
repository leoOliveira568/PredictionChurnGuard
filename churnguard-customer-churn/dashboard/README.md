# ChurnGuard Dashboard 2.0

Aplicação React/TypeScript para explorar os artefatos gerados pelos pipelines de
ciência de dados do ChurnGuard. A interface funciona como um centro de comando
de retenção e não depende de uma API em execução.

## Módulos

- visão executiva da carteira e dos drivers do modelo;
- explorador da fila de retenção com filtros, paginação, importação e exportação;
- benchmark de risco por coortes históricas;
- simulador financeiro de campanhas;
- laboratório de limiar, matriz de confusão, calibração e importância;
- planejador de experimento A/B;
- monitor de drift por PSI com processamento local de CSV.

## Dados

Antes de iniciar o dashboard, gere o contrato de dados na raiz do projeto:

```powershell
python src/export_dashboard_data.py
```

O comando cria `dashboard/public/data/churnguard-dashboard.json` usando somente
artefatos reproduzíveis do projeto. O arquivo inclui a fila de clientes ativos,
coortes pontuadas out-of-fold, previsões do holdout e o baseline de drift.

## Execução local

Requer Node.js 22.13 ou superior.

```powershell
npm install
npm run dev
```

Acesse `http://localhost:3000`.

## Validação

```powershell
npm run lint
npm test
```

Uploads de CSV são lidos no próprio navegador. Nenhum dado é persistido ou
enviado para um backend. O projeto pode ser publicado em uma plataforma
compatível com a saída do vinext.
