# 🚗 ERP de Reserva de Veículo

Sistema web simples para gerenciar reservas de um carro corporativo.
**Stack:** Python + FastAPI + MongoDB

---

## ✅ Pré-requisitos

1. **Python 3.10+** → https://python.org/downloads
2. **MongoDB Community** → https://www.mongodb.com/try/download/community
   - Instale e deixe rodando na porta padrão `27017`
   - Não precisa criar banco ou coleção — o sistema cria automaticamente

---

## 🚀 Como rodar

### 1. Abra a pasta no VSCode
```
Arquivo → Abrir Pasta → selecione a pasta `car-erp`
```

### 2. Abra o terminal integrado
```
Terminal → Novo Terminal   (ou Ctrl+`)
```

### 3. Crie o ambiente virtual e instale as dependências
```bash
# Windows
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

# Mac / Linux
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 4. Inicie o servidor
```bash
uvicorn main:app --reload --port 8000
```

### 5. Acesse no navegador
```
http://localhost:8000
```

---

## 📋 Funcionalidades

| Regra | O que faz |
|---|---|
| **RN01** | Bloqueia conflito de reservas — não deixa dois funcionários reservar o mesmo período |
| **RN02** | Calendário público — qualquer um vê quem reservou e quando |
| **RN03** | Cada reserva salva nome, data/hora de saída e devolução |
| **RN07** | Histórico completo com KM percorrido e estatísticas |

---

## 🗂 Estrutura do projeto

```
car-erp/
├── main.py           # Backend FastAPI (rotas e regras de negócio)
├── requirements.txt  # Dependências Python
├── templates/
│   └── index.html    # Frontend completo (HTML + CSS + JS)
└── README.md         # Este arquivo
```

---

## 🌐 API disponível

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/reservations` | Lista todas as reservas |
| POST | `/api/reservations` | Cria nova reserva |
| GET | `/api/reservations/calendar?year=&month=` | Reservas do mês |
| GET | `/api/check?start=&end=` | Verifica disponibilidade |
| PATCH | `/api/reservations/{id}/close` | Encerra reserva (registra KM) |
| DELETE | `/api/reservations/{id}` | Cancela reserva |
| GET | `/api/history` | Histórico de uso |
| GET | `/docs` | Documentação automática da API (Swagger) |

---

## ⚙️ Variável de ambiente (opcional)

Se o MongoDB estiver em outro servidor:
```bash
# Windows
set MONGO_URL=mongodb://192.168.0.7:27017

# Mac/Linux
export MONGO_URL=mongodb://usuario:senha@servidor:27017
```

---

## 💡 Dicas

- Acesse `http://localhost:8000/docs` para ver e testar todos os endpoints da API
- O MongoDB armazena tudo no banco `car_erp`, coleção `reservations`
- Para parar o servidor: `Ctrl+C` no terminal
