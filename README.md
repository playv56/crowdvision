# CrowdVision

CrowdVision is a crowd-management dashboard for large venues. It simulates how a venue fills up over the next 15 minutes, turns that into a risk score with directives for staff, and guides a visitor to the nearest gate in an emergency. A team built it at a hackathon in January 2026.

![The App page with a simulated evening rush](docs/screenshots/app.png)

> All data is simulated. The venue, its gates and its visitors are made up, and nothing is connected to cameras, sensors or an online map. Do not use it in a real emergency.

## Run it

You need Python 3.11 or newer.

macOS and Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

Windows (PowerShell):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
streamlit run app.py
```

If PowerShell refuses to run the activation script, leave that line out and put `.venv\Scripts\python -m` in front of the other commands on this page.

The app opens at http://localhost:8501. The first diagnostic trains the forecast model, which takes a few seconds.

## Pages

**Welcome** introduces the concept and suggests a demo flow. The integrations it names (Google Maps, municipality GIS, IoT sensors, CCTV) are ideas for a real deployment and are not built.

![Welcome page](docs/screenshots/welcome.png)

**App** has the sidebar controls: hour, weekend, event, entry and exit capacity, crowd behaviour and prediction horizon. They set up the simulation, which gives the heatmap, the three busiest grid cells, the risk score and the directives. "Run real-time diagnostic" adds the forecast model's estimate to the score.

**Emergency** points to the nearest gate with a distance ring, an arrow and a small map. "Get My Location" asks the browser for a position, and the demo venue is then placed around it. The position is used inside the page only and is never sent to the server.

![Emergency page](docs/screenshots/emergency.png)

Browsers share a location only with `localhost` or an HTTPS address. You can also type a position. The arrow shows the true bearing on the map and does not follow the direction the phone is facing.

## How it works

The venue is a 4 by 4 grid of zones. Each has a capacity, an arrival rate and an exit rate. Every simulated minute a zone gains its arrivals and loses its exits, limited to 120% of capacity. The heatmap spreads each zone over 25 cells, with a fixed random pattern because people do not stand evenly.

**Risk score (0 to 100).** Average density gives up to 50 points and the forecast's chance of a busy hour up to 25. Evening hours, weekends, events, reduced gates, panic and looking ahead add fixed points. From 40 the score is medium, from 65 high and from 85 critical.

**Effect of actions.** The app also simulates two actions and states what they change: opening a gate raises a zone's exit rate by 50%, and diverting arrivals lowers its arrival rate by 30%. These percentages are assumptions, kept in `apply_recommendations` so that measured values can replace them.

**Forecast.** A random forest estimates whether an hour will be quiet, normal or busy. It learns from 20,000 synthetic rows labelled by three simple rules, with 8% of labels reassigned at random. It scores 95% on rows it has not seen, which tests the training pipeline and says nothing about accuracy at a real venue.

```
app.py                        The three pages
crowdvision/operations.py     Controls, heatmap, risk score and directives
crowdvision/simulation.py     Zones, look-ahead and suggested actions
crowdvision/dataset.py        Synthetic training data
crowdvision/model.py          Training, saving and predicting
crowdvision/venue.py          The made-up venue and its drawn plan
crowdvision/emergency.*       The Emergency page, which runs in the browser
crowdvision/style.css         Look of the pages
```

The trained model is created on your computer and not stored in the repository, because saved scikit-learn models only load reliably in the version that wrote them. To retrain it and see the evaluation:

```bash
python -m crowdvision.model
```

## Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
python -m ruff check .
python -m ruff format --check .
```

The distance and bearing code is JavaScript. Its tests need Node.js 20 or newer:

```bash
node --test tests/emergency.test.mjs
```

## Limits

- Zones fill and empty on their own. People do not walk from one zone to the next.
- Suggested actions do not have a cost or a delay.
- The points in the risk score are chosen by hand and not calibrated.
- A real deployment would need live counts from cameras or gates in place of the simulated numbers.

## License

[MIT](LICENSE)
