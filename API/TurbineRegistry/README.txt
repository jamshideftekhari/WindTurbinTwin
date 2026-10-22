================================================================================
  WindCore IIoT  —  SVC-1  Turbine Registry
  Port 8001  |  FastAPI  |  SQLite  |  MQTT  |  JWT
================================================================================

WHAT THIS SERVICE DOES
────────────────────────────────────────────────────────────────────────────────
This is the identity and commissioning service for the Wind Turbine Digital
Twin system.  It owns three aggregates:

  Turbine     — hardware identity, model, GPS coordinates, rated power
  WindFarm    — a named group of turbines at a geographic location
  PiNode      — the Raspberry Pi hardware node paired to a turbine

It is the reference data service.  All other services (Telemetry Ingestion,
Operational State) look up TurbineId here.

Written rarely (one-time commissioning).  Read frequently.

After a successful write it publishes a domain event to the MQTT broker so
downstream services can react without polling this API.

This service is SVC-1 in the windtwin-mvp-design.docx architecture.


PREREQUISITES
────────────────────────────────────────────────────────────────────────────────
  Python 3.11 or later
  pip

Optional (for MQTT events):
  Mosquitto MQTT broker running on localhost:1883
  If the broker is not running, set MQTT_ENABLED=false in .env and all
  MQTT publishes will be silently skipped.


QUICK START
────────────────────────────────────────────────────────────────────────────────
1. Open a terminal and navigate to this folder:

       cd API/TurbineRegistry

2. Create and activate a virtual environment:

       python -m venv .venv

       Windows:   .venv\Scripts\activate
       Mac/Linux: source .venv/bin/activate

3. Install dependencies:

       pip install -r requirements.txt
       or  pip install --prefer-binary -r requirements.txt // it's worked for me

       or  If it still fails — one package has no 3.14 wheel yet — 
       the fastest fix is a Python 3.12 venv alongside your 3.14 install:
       py -3.12 -m venv .venv
       .venv\Scripts\activate
       pip install --prefer-binary -r requirements.txt

4. Create your environment file:

       copy .env.example .env          (Windows)
       cp   .env.example .env          (Mac / Linux)

   Edit .env and set at minimum:

       JWT_SECRET_KEY=<any long random string>
       ADMIN_PASSWORD=<your admin password>

5. Start the server:

       uvicorn app.main:app --reload --port 8001

6. Open the interactive API docs in your browser:

       http://localhost:8001/docs      (Swagger UI — try every endpoint here)
       http://localhost:8001/redoc     (ReDoc — cleaner reading view)
       http://localhost:8001/health    (quick status check, no auth needed)


AUTHENTICATION
────────────────────────────────────────────────────────────────────────────────
The API uses JWT Bearer tokens.  Every endpoint except /health and /auth/token
requires a valid token.

Step 1 — Get a token
  POST /auth/token
  Body: { "username": "admin", "password": "<your ADMIN_PASSWORD from .env>" }
  Response: { "access_token": "eyJ...", "token_type": "bearer", "expires_in": 3600 }

Step 2 — Use the token
  Add the header to every request:
    Authorization: Bearer eyJ...

  In Swagger UI (/docs):
    Click the green "Authorize" button (top right)
    Paste:  Bearer eyJ...
    Click Authorize

Seed users (passwords set in .env):

  Username      Role              What they can do
  ──────────────────────────────────────────────────────────────────────
  admin         admin             Everything — commission, decommission,
                                  create farms, manage Pi nodes
  operator      operator          Update turbine details, assign to farms
  field_tech    field_tech        Register and deregister Pi nodes

NOTE: These users are defined in-memory for the MVP.  In production they
would be managed by Keycloak (see windtwin-mvp-design.docx §1.2).


REST API ENDPOINTS
────────────────────────────────────────────────────────────────────────────────

  Health
  ──────
  GET  /health                  No auth.  Returns service status.
  GET  /me                      Returns your decoded JWT claims.

  Auth
  ────
  POST /auth/token              Get a JWT. Body: {username, password}

  Turbines
  ────────
  GET    /turbines              List all turbines.
                                Query params: ?farm_id=  ?status=
                                status values: Unregistered | Active | Decommissioned

  POST   /turbines              Commission a new turbine.       [admin]
                                Body: {name, model, rated_power_kw, farm_id*, lat*, lng*}
                                * optional
                                Returns 201 + TurbineCommissioned event.

  GET    /turbines/{id}         Get a single turbine by ID.

  PATCH  /turbines/{id}         Update turbine fields.          [admin, operator]
                                Only include fields you want to change.
                                Allowed: name, model, rated_power_kw, lat, lng

  DELETE /turbines/{id}         Decommission (soft delete).     [admin]
                                Sets status=Decommissioned. Record is kept.
                                Returns TurbineDecommissioned event.

  Farms
  ─────
  GET    /farms                 List all farms.
  POST   /farms                 Create a farm.                  [admin]
                                Body: {name, location*}
  GET    /farms/{id}            Get a farm by ID.
  DELETE /farms/{id}            Delete a farm.                  [admin]
                                Fails if any turbines are still assigned.
  GET    /farms/{id}/turbines   List turbines in a farm.
  POST   /farms/{id}/turbines   Assign a turbine to a farm.     [admin, operator]
                                Body: {turbine_id}

  Pi Nodes
  ────────
  POST   /turbines/{id}/pi-node  Pair a Raspberry Pi to a turbine. [admin, field_tech]
                                 Body: {mac_address, mqtt_client_id}
                                 mac_address format: dc:a6:32:01:00:01
                                 Turbine status changes Unregistered → Active.
                                 Returns PiNodeRegistered event.

  GET    /turbines/{id}/pi-node  Get the active Pi node for a turbine.

  DELETE /turbines/{id}/pi-node  Deregister (unlink) a Pi node. [admin, field_tech]
                                 Use this before swapping hardware.
                                 Returns PiNodeDeregistered event.


TURBINE STATUS LIFECYCLE
────────────────────────────────────────────────────────────────────────────────

  Unregistered  →  Active          (when first Pi node is paired)
  Active        →  Decommissioned  (DELETE /turbines/{id})

  Decommissioned turbines:
    - Cannot be updated
    - Cannot have Pi nodes paired
    - Cannot be assigned to farms
    - Record is retained for audit


MQTT DOMAIN EVENTS PUBLISHED
────────────────────────────────────────────────────────────────────────────────
Each successful write publishes one event to the MQTT broker at QoS-1.

  Topic                                      Trigger
  ─────────────────────────────────────────────────────────────────────────────
  events/registry/turbine-commissioned       POST /turbines
  events/registry/turbine-updated            PATCH /turbines/{id}
  events/registry/turbine-decommissioned     DELETE /turbines/{id}
  events/registry/pi-node-registered         POST /turbines/{id}/pi-node
  events/registry/pi-node-deregistered       DELETE /turbines/{id}/pi-node
  events/registry/farm-created               POST /farms
  events/registry/turbine-assigned-to-farm   POST /farms/{id}/turbines

All event payloads include:
  event_type      string  name of the event
  turbine_id      string  which turbine
  ts              string  ISO-8601 UTC timestamp
  schema_version  string  "1.0"

If the MQTT broker is not running, the HTTP response is still returned
successfully.  The missed event is logged as a WARNING.

To disable MQTT entirely, set MQTT_ENABLED=false in .env.


FILE STRUCTURE
────────────────────────────────────────────────────────────────────────────────

  API/TurbineRegistry/
  ├── app/
  │   ├── main.py          FastAPI app factory, lifespan, CORS, health endpoint
  │   ├── config.py        All settings — loaded from .env via pydantic-settings
  │   ├── database.py      Async SQLAlchemy engine, session factory, Base class
  │   ├── models.py        ORM models: Farm, Turbine, PiNode
  │   ├── schemas.py       Pydantic v2 request and response shapes
  │   ├── auth.py          JWT creation, bcrypt verification, require_role()
  │   ├── mqtt.py          Fire-and-forget MQTT publisher, typed event helpers
  │   └── routers/
  │       ├── auth.py      POST /auth/token
  │       ├── turbines.py  Turbine CRUD
  │       ├── farms.py     Farm CRUD + turbine assignment
  │       └── pi_nodes.py  Pi node register / get / deregister
  ├── requirements.txt
  ├── .env.example         Copy to .env and fill in secrets
  └── README.txt           This file


ENVIRONMENT VARIABLES  (.env)
────────────────────────────────────────────────────────────────────────────────

  Variable               Default                        Description
  ─────────────────────────────────────────────────────────────────────────────
  JWT_SECRET_KEY         dev-secret-change-in-prod      Signing key for JWTs.
                                                         MUST be changed in prod.
  JWT_ALGORITHM          HS256                           JWT signing algorithm.
  JWT_EXPIRE_MINUTES     60                              Token lifetime (minutes).

  ADMIN_PASSWORD         admin-secret                   Password for admin user.
  OPERATOR_PASSWORD      op-secret                      Password for operator.
  FIELD_TECH_PASSWORD    ft-secret                      Password for field_tech.

  DATABASE_URL           sqlite+aiosqlite:///./turbines.db  SQLite file path.

  MQTT_HOST              localhost                       MQTT broker hostname.
  MQTT_PORT              1883                            MQTT broker port.
  MQTT_USERNAME          (empty)                        Broker auth username.
  MQTT_PASSWORD          (empty)                        Broker auth password.
  MQTT_ENABLED           true                           Set false to skip MQTT.


EXAMPLE WORKFLOW  (using curl)
────────────────────────────────────────────────────────────────────────────────

  # 1. Get a token
  curl -s -X POST http://localhost:8001/auth/token \
       -H "Content-Type: application/json" \
       -d '{"username":"admin","password":"admin-secret"}' \
       | python -m json.tool

  # Set TOKEN to the access_token value from above
  TOKEN=eyJ...

  # 2. Create a farm
  curl -s -X POST http://localhost:8001/farms \
       -H "Authorization: Bearer $TOKEN" \
       -H "Content-Type: application/json" \
       -d '{"name":"North Sea Alpha","location":"North Sea, UK"}' \
       | python -m json.tool

  # 3. Commission a turbine
  curl -s -X POST http://localhost:8001/turbines \
       -H "Authorization: Bearer $TOKEN" \
       -H "Content-Type: application/json" \
       -d '{"name":"Alpha-01","model":"Vestas V90","rated_power_kw":2000,
            "lat":53.4808,"lng":2.2426}' \
       | python -m json.tool

  # 4. Assign turbine to the farm  (use the IDs returned above)
  curl -s -X POST http://localhost:8001/farms/<farm_id>/turbines \
       -H "Authorization: Bearer $TOKEN" \
       -H "Content-Type: application/json" \
       -d '{"turbine_id":"<turbine_id>"}' \
       | python -m json.tool

  # 5. Register a Pi node (turbine becomes Active)
  curl -s -X POST http://localhost:8001/turbines/<turbine_id>/pi-node \
       -H "Authorization: Bearer $TOKEN" \
       -H "Content-Type: application/json" \
       -d '{"mac_address":"dc:a6:32:01:00:01","mqtt_client_id":"pi-T-001"}' \
       | python -m json.tool

  # 6. List all turbines
  curl -s http://localhost:8001/turbines \
       -H "Authorization: Bearer $TOKEN" \
       | python -m json.tool


RELATED SERVICES  (not yet built)
────────────────────────────────────────────────────────────────────────────────
  SVC-2  Telemetry Ingestion   Port 8002   (subscribes to pi-node-registered)
  SVC-3  Operational State     Port 8003   (subscribes to turbine-commissioned)


================================================================================
