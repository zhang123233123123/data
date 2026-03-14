import { useEffect, useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip as RechartsTooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { CircleMarker, MapContainer, Popup, TileLayer } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'
import './App.css'

type EstateRecord = {
  estate_name: string
  district_id: string
  lat: number
  lon: number
  priority_score: number
  recommended_action: string
  reason_summary: string
  nearby_points_300m: number
  nearby_points_500m: number
  nearby_material_categories_500m: number
  district_pressure_score: number
  weighted_supply_500m: number
}

type DistrictRecord = {
  district_id: string
  district_recycling_points: number
  district_estate_nodes: number
  avg_estate_supply_500m: number
  district_recycling_per_estate: number
  district_pressure_score: number
}

type RecyclingPoint = {
  lat: number
  lon: number
  district_id: string
  legend: string
}

type RawRecyclingPoint = Omit<RecyclingPoint, 'legend'> & {
  legend: string | null
}

type FrontendData = {
  meta: {
    title: string
    subtitle: string
    period: string
  }
  stats: {
    recyclingPoints: number
    estateNodes: number
    highPriorityEstates: number
    zeroAccessEstates: number
    topCandidateCount: number
  }
  equityContext: {
    publicRentalIncome: number
    privatePermanentIncome: number
  }
  topCandidates: EstateRecord[]
  estates: EstateRecord[]
  districts: DistrictRecord[]
  recyclingPoints: RecyclingPoint[]
}

type RawFrontendData = Omit<FrontendData, 'recyclingPoints'> & {
  recyclingPoints: RawRecyclingPoint[]
}

const MAP_CENTER: [number, number] = [22.3193, 114.1694]

function compactAction(action: string) {
  if (action.startsWith('Weekly')) return 'Weekly support'
  if (action.startsWith('Bi-weekly')) return 'Bi-weekly support'
  if (action.startsWith('Pilot')) return 'Pilot support'
  return action
}

function formatIncome(value: number) {
  return `HK$${value.toLocaleString()}`
}

function sanitizeFrontendData(payload: RawFrontendData): FrontendData {
  return {
    ...payload,
    recyclingPoints: payload.recyclingPoints.map((point) => ({
      ...point,
      legend: point.legend ?? 'Unknown',
    })),
  }
}

function App() {
  const [data, setData] = useState<FrontendData | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [selectedDistrict, setSelectedDistrict] = useState('All districts')
  const [listMode, setListMode] = useState<'10' | '25' | 'all'>('10')
  const [activeEstateName, setActiveEstateName] = useState<string | null>(null)

  useEffect(() => {
    let cancelled = false

    async function load() {
      try {
        const response = await fetch('/data/frontend_data.json')
        if (!response.ok) {
          throw new Error(`Failed to load frontend data: ${response.status}`)
        }

        const rawText = await response.text()
        const normalizedText = rawText.replace(/:\s*NaN(?=\s*[,}])/g, ': null')
        const payload = sanitizeFrontendData(JSON.parse(normalizedText) as RawFrontendData)

        if (!cancelled) {
          setData(payload)
        }
      } catch (loadError) {
        if (!cancelled) {
          setError(loadError instanceof Error ? loadError.message : 'Unknown loading error')
        }
      }
    }

    load()
    return () => {
      cancelled = true
    }
  }, [])

  const districts = data ? ['All districts', ...data.districts.map((item) => item.district_id)] : ['All districts']
  const filteredEstates = data
    ? data.estates.filter((estate) => selectedDistrict === 'All districts' || estate.district_id === selectedDistrict)
    : []
  const visibleEstates =
    listMode === 'all' ? filteredEstates : filteredEstates.slice(0, Number.parseInt(listMode, 10))

  useEffect(() => {
    if (!data) {
      return
    }
    const scopedEstates = data.estates.filter(
      (estate) => selectedDistrict === 'All districts' || estate.district_id === selectedDistrict,
    )
    if (!scopedEstates.length) {
      setActiveEstateName(null)
      return
    }
    if (!activeEstateName || !scopedEstates.some((estate) => estate.estate_name === activeEstateName)) {
      setActiveEstateName(scopedEstates[0].estate_name)
    }
  }, [data, selectedDistrict, activeEstateName])

  const activeEstate = filteredEstates.find((estate) => estate.estate_name === activeEstateName) ?? filteredEstates[0] ?? null
  const scopedDistricts = data
    ? data.districts.filter((district) => selectedDistrict === 'All districts' || district.district_id === selectedDistrict)
    : []
  const chartDistricts = selectedDistrict === 'All districts' ? scopedDistricts.slice(0, 8) : scopedDistricts
  const visibleRecyclingPoints = data
    ? data.recyclingPoints.filter((point) => selectedDistrict === 'All districts' || point.district_id === selectedDistrict)
    : []
  const mapEstateNodes = selectedDistrict === 'All districts' ? filteredEstates.slice(0, 180) : filteredEstates
  const topCandidates = filteredEstates.slice(0, 10)

  if (error) {
    return (
      <div className="loading-state">
        <div className="loading-card">
          <p className="eyebrow">Load error</p>
          <h1>Frontend data could not be loaded.</h1>
          <p>{error}</p>
        </div>
      </div>
    )
  }

  if (!data) {
    return (
      <div className="loading-state">
        <div className="loading-card">
          <p className="eyebrow">Preparing planning board</p>
          <h1>Loading the recycling gap story…</h1>
          <p>Fetching ranked estates, district pressure metrics, and map layers from the generated demo outputs.</p>
        </div>
      </div>
    )
  }

  return (
    <div className="app-shell">
      <header className="hero-shell">
        <div className="hero-copy">
          <p className="eyebrow">CUHK Data Hack 2026 · Single-page evidence board</p>
          <h1>{data.meta.title}</h1>
          <p className="hero-subtitle">{data.meta.subtitle}</p>
          <p className="hero-thesis">
            Hong Kong has a wide recycling network, but access is still uneven. This board highlights where service gaps are most likely and where mobile recycling support can be deployed first.
          </p>
        </div>

        <div className="hero-metrics">
          <article className="metric-card">
            <p className="metric-label">Official recycling points</p>
            <p className="metric-value">{data.stats.recyclingPoints.toLocaleString()}</p>
            <p className="metric-note">现有官方回收点</p>
          </article>
          <article className="metric-card metric-card-warn">
            <p className="metric-label">Estates with no point within 300m</p>
            <p className="metric-value">{data.stats.zeroAccessEstates}</p>
            <p className="metric-note">300 米内零点位住宅节点</p>
          </article>
          <article className="metric-card">
            <p className="metric-label">High-priority support estates</p>
            <p className="metric-value">{data.stats.highPriorityEstates}</p>
            <p className="metric-note">优先补位对象</p>
          </article>
        </div>
      </header>

      <main className="story-grid">
        <section className="board-card board-card-map">
          <div className="section-header">
            <div>
              <p className="eyebrow">01 · Spatial gap board</p>
              <h2>Where the biggest service gaps appear</h2>
            </div>
            <div className="control-row">
              <label className="select-wrap">
                <span>District / 地区</span>
                <select value={selectedDistrict} onChange={(event) => setSelectedDistrict(event.target.value)}>
                  {districts.map((district) => (
                    <option key={district} value={district}>
                      {district}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          </div>

          <div className="map-note">
            The map combines the official recycling network with ranked residential estate nodes. Redder circles indicate higher priority for mobile support.
          </div>

          <div className="map-frame">
            <div className="map-legend">
              <div className="legend-item">
                <span className="legend-swatch legend-swatch-supply" />
                Existing recycling point
              </div>
              <div className="legend-item">
                <span className="legend-swatch legend-swatch-node" />
                Estate node
              </div>
              <div className="legend-item">
                <span className="legend-swatch legend-swatch-top" />
                Top mobile support candidate
              </div>
            </div>

            <MapContainer center={MAP_CENTER} zoom={11.2} className="planning-map" scrollWheelZoom={false} preferCanvas>
              <TileLayer
                url="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png"
                attribution='&copy; OpenStreetMap contributors &copy; CARTO'
              />

              {visibleRecyclingPoints.map((point, index) => (
                <CircleMarker
                  key={`${point.lat}-${point.lon}-${index}`}
                  center={[point.lat, point.lon]}
                  radius={1.7}
                  pathOptions={{
                    color: '#6a7a71',
                    fillColor: '#6a7a71',
                    fillOpacity: 0.4,
                    weight: 0,
                  }}
                />
              ))}

              {mapEstateNodes.map((estate) => {
                const isTop = topCandidates.some((candidate) => candidate.estate_name === estate.estate_name)
                const isActive = activeEstate?.estate_name === estate.estate_name
                return (
                  <CircleMarker
                    key={estate.estate_name}
                    center={[estate.lat, estate.lon]}
                    radius={isActive ? 7 : isTop ? 5.5 : 4}
                    eventHandlers={{ click: () => setActiveEstateName(estate.estate_name) }}
                    pathOptions={{
                      color: isActive ? '#6d2e1e' : isTop ? '#a64a2a' : '#8c3c1d',
                      fillColor: isActive ? '#d46f3a' : '#c95b31',
                      fillOpacity: isActive ? 0.92 : isTop ? 0.78 : 0.42,
                      weight: isActive ? 2.5 : 1,
                    }}
                  >
                    <Popup>
                      <div className="popup-card">
                        <p className="popup-score">Priority score {estate.priority_score.toFixed(2)}</p>
                        <h3>{estate.estate_name}</h3>
                        <p>{estate.district_id}</p>
                        <ul>
                          <li>{compactAction(estate.recommended_action)}</li>
                          <li>{estate.nearby_points_300m} points within 300m</li>
                          <li>{estate.nearby_material_categories_500m} material categories within 500m</li>
                        </ul>
                      </div>
                    </Popup>
                  </CircleMarker>
                )
              })}
            </MapContainer>
          </div>
        </section>

        <aside className="board-card board-card-sidebar">
          <div className="section-header">
            <div>
              <p className="eyebrow">02 · Priority ranking</p>
              <h2>Who needs support first</h2>
            </div>
          </div>

          <div className="list-controls">
            <button className={listMode === '10' ? 'chip chip-active' : 'chip'} onClick={() => setListMode('10')}>
              Top 10
            </button>
            <button className={listMode === '25' ? 'chip chip-active' : 'chip'} onClick={() => setListMode('25')}>
              Top 25
            </button>
            <button className={listMode === 'all' ? 'chip chip-active' : 'chip'} onClick={() => setListMode('all')}>
              All ranked
            </button>
          </div>

          <div className="ranking-list">
            {visibleEstates.map((estate, index) => {
              const isActive = activeEstate?.estate_name === estate.estate_name
              return (
                <button
                  key={estate.estate_name}
                  type="button"
                  className={isActive ? 'ranking-card ranking-card-active' : 'ranking-card'}
                  onClick={() => setActiveEstateName(estate.estate_name)}
                >
                  <div className="ranking-card-head">
                    <span className="ranking-index">{String(index + 1).padStart(2, '0')}</span>
                    <span className="score-pill">{estate.priority_score.toFixed(1)}</span>
                  </div>
                  <h3>{estate.estate_name}</h3>
                  <p className="ranking-district">{estate.district_id}</p>
                  <p className="ranking-reason">{estate.reason_summary}</p>
                </button>
              )
            })}
          </div>
        </aside>

        <section className="board-card board-card-wide">
          <div className="section-header">
            <div>
              <p className="eyebrow">03 · Why these locations</p>
              <h2>District pressure and estate-level evidence</h2>
            </div>
          </div>

          <div className="evidence-grid">
            <div className="chart-panel">
              <div className="chart-copy">
                <h3>District pressure ranking</h3>
                <p>
                  Pressure rises when residential estate nodes are numerous relative to the existing recycling network. This is a district signal, not a routing result.
                </p>
              </div>
              <div className="chart-shell">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartDistricts} layout="vertical" margin={{ top: 10, right: 20, left: 12, bottom: 10 }}>
                    <CartesianGrid strokeDasharray="3 3" horizontal={false} stroke="#d8d0c2" />
                    <XAxis type="number" stroke="#5d574f" fontSize={12} />
                    <YAxis dataKey="district_id" type="category" width={92} stroke="#5d574f" fontSize={11} />
                    <RechartsTooltip
                      contentStyle={{
                        backgroundColor: '#fffdf8',
                        borderColor: '#c8bea9',
                        borderRadius: '12px',
                        color: '#221d19',
                      }}
                    />
                    <Bar dataKey="district_pressure_score" fill="#b6552d" radius={[0, 8, 8, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="detail-panel">
              <p className="eyebrow">Focused estate</p>
              {activeEstate ? (
                <>
                  <h3>{activeEstate.estate_name}</h3>
                  <p className="detail-district">{activeEstate.district_id}</p>
                  <div className="detail-metrics">
                    <div>
                      <span>Priority score</span>
                      <strong>{activeEstate.priority_score.toFixed(2)}</strong>
                    </div>
                    <div>
                      <span>Points within 300m</span>
                      <strong>{activeEstate.nearby_points_300m}</strong>
                    </div>
                    <div>
                      <span>Material categories</span>
                      <strong>{activeEstate.nearby_material_categories_500m}</strong>
                    </div>
                    <div>
                      <span>District pressure</span>
                      <strong>{activeEstate.district_pressure_score.toFixed(1)}</strong>
                    </div>
                  </div>
                  <div className="reason-box">
                    <p className="reason-title">Why it rises in the ranking</p>
                    <p>{activeEstate.reason_summary}</p>
                  </div>
                  <div className="reason-box reason-box-soft">
                    <p className="reason-title">Recommended intervention</p>
                    <p>{compactAction(activeEstate.recommended_action)}</p>
                  </div>
                </>
              ) : (
                <p>No estate is available under the current district filter.</p>
              )}
            </div>
          </div>
        </section>

        <section className="board-card board-card-footer">
          <div className="section-header">
            <div>
              <p className="eyebrow">04 · Intervention and limits</p>
              <h2>What this board can claim</h2>
            </div>
          </div>

          <div className="footer-grid">
            <div className="method-card">
              <h3>Scoring logic</h3>
              <ul>
                <li>Immediate access: nearby recycling points within 300m</li>
                <li>Service richness: weighted supply and material variety within 500m</li>
                <li>District pressure: recycling points relative to estate nodes</li>
                <li>Feasibility: proximity to existing waste-management facilities</li>
              </ul>
            </div>

            <div className="method-card">
              <h3>Equity context</h3>
              <p>
                In {data.meta.period}, median monthly household income was {formatIncome(data.equityContext.publicRentalIncome)} for public rental housing versus{' '}
                {formatIncome(data.equityContext.privatePermanentIncome)} for private permanent housing.
              </p>
              <p className="method-note">This supports the equity framing, but it is contextual and not directly part of the estate ranking formula.</p>
            </div>

            <div className="method-card">
              <h3>Boundaries</h3>
              <ul>
                <li>This is a prioritization board, not a real-time dispatch engine.</li>
                <li>Residential estate nodes come from the BO-based dataset and should not be presented as strict public-housing rankings.</li>
                <li>No claim is made about downstream recycling outcomes or route optimality.</li>
              </ul>
            </div>
          </div>
        </section>
      </main>
    </div>
  )
}

export default App
