import { useEffect, useMemo, useState } from "react";
import type { FormEvent, ReactNode } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  ArrowDownToLine,
  Check,
  ChevronDown,
  Clock3,
  FileChartColumnIncreasing,
  House,
  Info,
  LoaderCircle,
  MapPin,
  Route,
  Search,
  TrainFront,
  X,
} from "lucide-react";

type Page = "Dashboard" | "Route Enquiry" | "Analysis Reports" | "About";
type Station = { Station_Code: string; Station_Name: string };
type Filters = { station: string; train: string; category: string; route: string };
type Analytics = {
  kpis: {
    totalTrains: number;
    totalStations: number;
    averageJourneyHours: number | null;
    averageJourneyLabel: string;
    totalRoutes: number;
    scheduleRecords: number;
  };
  durationByCategory: { category: string; label: string; averageHours: number; journeyCount: number }[];
  trainDistribution: { category: string; count: number; percentage: number }[];
  topStations: { stationName: string; stationCode: string; trainCount: number }[];
  insights: Record<string, string>;
  durationThresholds: { shortMaxHours: number; mediumMaxHours: number };
};
type ReportSection = {
  [key: string]: unknown;
};
type Reports = {
  dataset: { rows: number; columns: number; columnNames: string[]; filteredRows: number };
  level1: { trainRouteGroups: number; stationRecordCount: number; trainOverview: ReportSection[]; totalTrainOverviewRows: number };
  level2: { journeyCount: number; validDurationCount: number; journeys: ReportSection[]; totalJourneyRows: number; thresholds: { shortMaxHours: number; mediumMaxHours: number } };
  level3: { missingValues: Record<string, number>; duplicateRows: number; missingTimeCells: number; invalidTimeCells: number };
  level4: { topStations: ReportSection[]; journeyDurationsByCategory: Analytics["durationByCategory"] };
  level5: { routeDistribution: ReportSection[]; stationRouteCrosstab: ReportSection[]; stationDurationCrosstab: ReportSection[]; stationTrainPivot: ReportSection[] };
  level6: { stationCount: number; note: string };
};
type RouteMatch = {
  Train_No: string | number;
  Route_Number: string | number | null;
  Start_Station: string;
  End_Station: string;
  Route_Sequence: string;
  Departure_Time: string | null;
  Arrival_Time: string | null;
  Estimated_Duration: string | null;
  Duration_Status: string;
  Station_Count: number;
  Transfer_Station?: string | null;
  Connection_Wait?: string | null;
};
type RouteResult = {
  source: string;
  destination: string;
  journeyType: "direct" | "one-transfer" | "none";
  matchCount: number;
  matches: RouteMatch[];
};
type FiltersResponse = { stations: Station[]; trainNumbers: string[]; routeNumbers: string[] };

const COLORS = ["#2878e8", "#ff9630", "#22a665"];
const CATEGORIES = ["Short", "Medium", "Long"];

async function getJson<T>(url: string): Promise<T> {
  const response = await fetch(url);
  const result = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(result.error ?? result.detail ?? `Request failed (${response.status})`);
  }
  return result as T;
}

function queryString(filters: Filters): string {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value && !value.startsWith("All ")) params.set(key, value);
  }
  const query = params.toString();
  return query ? `?${query}` : "";
}

function formatNumber(value: number): string {
  return new Intl.NumberFormat("en-IN").format(value);
}

function App() {
  const [page, setPage] = useState<Page>("Dashboard");
  const [filters, setFilters] = useState<Filters>({
    station: "",
    train: "",
    category: "",
    route: "",
  });
  const [options, setOptions] = useState<FiltersResponse | null>(null);
  const [analytics, setAnalytics] = useState<Analytics | null>(null);
  const [reports, setReports] = useState<Reports | null>(null);
  const [loadingAnalytics, setLoadingAnalytics] = useState(true);
  const [loadingReports, setLoadingReports] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    getJson<FiltersResponse>("/api/filters")
      .then(setOptions)
      .catch((reason: Error) => setError(reason.message));
  }, []);

  useEffect(() => {
    let active = true;
    setLoadingAnalytics(true);
    getJson<Analytics>(`/api/analytics${queryString(filters)}`)
      .then((data) => {
        if (active) {
          setAnalytics(data);
          setError("");
        }
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message);
      })
      .finally(() => {
        if (active) setLoadingAnalytics(false);
      });
    return () => {
      active = false;
    };
  }, [filters]);

  useEffect(() => {
    if (page !== "Analysis Reports") return;
    let active = true;
    setLoadingReports(true);
    getJson<Reports>(`/api/reports${queryString(filters)}`)
      .then((data) => {
        if (active) setReports(data);
      })
      .catch((reason: Error) => {
        if (active) setError(reason.message);
      })
      .finally(() => {
        if (active) setLoadingReports(false);
      });
    return () => {
      active = false;
    };
  }, [page, filters]);

  const stationNames = useMemo(
    () => [...new Set((options?.stations ?? []).map((item) => item.Station_Name))].sort((a, b) => a.localeCompare(b)),
    [options],
  );
  const activeFilters = Object.values(filters).some(Boolean);

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark"><TrainFront size={42} strokeWidth={2.2} /></div>
          <strong>TrainAnalytics</strong>
          <span>Smart Rail Insights</span>
        </div>
        <nav className="main-nav" aria-label="Main navigation">
          <NavButton label="Dashboard" active={page === "Dashboard"} onClick={() => setPage("Dashboard")} icon={<House />} />
          <NavButton label="Route Enquiry" active={page === "Route Enquiry"} onClick={() => setPage("Route Enquiry")} icon={<Search />} />
          <NavButton label="Analysis Reports" active={page === "Analysis Reports"} onClick={() => setPage("Analysis Reports")} icon={<FileChartColumnIncreasing />} />
          <NavButton label="About" active={page === "About"} onClick={() => setPage("About")} icon={<Info />} />
        </nav>

        <div className="sidebar-image">
          <img src="/images/train_sidebar.png" alt="Passenger train on a railway line" />
        </div>
        <details className="filter-drawer" open={page === "Dashboard" || page === "Analysis Reports"}>
          <summary><Activity size={15} /> Dataset filters <ChevronDown size={14} /></summary>
          <FilterControl label="Station" value={filters.station} values={stationNames} onChange={(value) => setFilters((current) => ({ ...current, station: value }))} id="filter-station" disabled={!options} />
          <FilterControl label="Train number" value={filters.train} values={options?.trainNumbers ?? []} onChange={(value) => setFilters((current) => ({ ...current, train: value }))} id="filter-train" disabled={!options} />
          <FilterControl label="Route category" value={filters.category} values={CATEGORIES} onChange={(value) => setFilters((current) => ({ ...current, category: value }))} id="filter-category" />
          <FilterControl
            label="Route number"
            value={filters.route}
            values={options?.routeNumbers ?? []}
            onChange={(value) => setFilters((current) => ({ ...current, route: value }))}
            id="filter-route"
            disabled={!options || options.routeNumbers.length <= 1}
            hint={options && options.routeNumbers.length <= 1
              ? options.routeNumbers.length === 1
                ? `Only route number ${options.routeNumbers[0]} is supplied; this filter cannot narrow results.`
                : "No route numbers are supplied in this dataset."
              : undefined}
          />
          <button className="reset-filters" type="button" onClick={() => setFilters({ station: "", train: "", category: "", route: "" })}>
            <X size={14} /> Reset filters
          </button>
        </details>

        <div className="sidebar-credit">
          <span>Project by</span>
          <strong>Ramya Abothula</strong>
        </div>
      </aside>

      <main className="main-content">
        <header className="top-banner">
          <div>
            <h1>Train Schedule Analysis &amp; Route Enquiry System</h1>
            <p>Explore <span>•</span> Analyze <span>•</span> Plan Your Journey</p>
          </div>
          <img src="/images/train_header.png" alt="" aria-hidden="true" />
        </header>

        {error && <div className="alert error-alert" role="alert"><Info size={18} /> {error}</div>}
        {activeFilters && (
          <div className="filter-summary">
            Showing data for selected filters
            <button type="button" onClick={() => setFilters({ station: "", train: "", category: "", route: "" })}>Clear</button>
          </div>
        )}

        {page === "Dashboard" && (
          <Dashboard analytics={analytics} loading={loadingAnalytics} stations={options?.stations ?? []} />
        )}
        {page === "Route Enquiry" && <RoutePage stations={options?.stations ?? []} />}
        {page === "Analysis Reports" && (
          <ReportsPage reports={reports} loading={loadingReports} filters={filters} stations={options?.stations ?? []} />
        )}
        {page === "About" && <AboutPage />}
        <footer className="page-footer">Schedule-derived analysis • Not live train running information</footer>
      </main>
    </div>
  );
}

function NavButton({ label, active, icon, onClick }: { label: Page; active: boolean; icon: ReactNode; onClick: () => void }) {
  return (
    <button className={`nav-item${active ? " active" : ""}`} type="button" onClick={onClick} aria-current={active ? "page" : undefined}>
      {icon}<span>{label}</span>
    </button>
  );
}

function FilterControl({
  label,
  value,
  values,
  onChange,
  id,
  disabled = false,
  hint,
}: {
  label: string;
  value: string;
  values: string[];
  onChange: (value: string) => void;
  id: string;
  disabled?: boolean;
  hint?: string;
}) {
  return (
    <label className="filter-control" htmlFor={id}>
      <span>{label}</span>
      <select id={id} value={value} onChange={(event) => onChange(event.target.value)} disabled={disabled} aria-describedby={hint ? `${id}-hint` : undefined}>
        <option value="">All {label === "Route category" ? "Categories" : label === "Route number" ? "Routes" : label === "Train number" ? "Trains" : "Stations"}</option>
        {values.map((item) => <option key={item} value={item}>{item}</option>)}
      </select>
      {hint && <small id={`${id}-hint`}>{hint}</small>}
    </label>
  );
}

function Dashboard({ analytics, loading, stations }: { analytics: Analytics | null; loading: boolean; stations: Station[] }) {
  if (loading && !analytics) return <LoadingPanel />;
  if (!analytics) return <EmptyPanel message="No analytics are available. Confirm that the processed schedule is present." />;
  const { kpis } = analytics;
  return (
    <div className="dashboard-content">
      <section className="kpi-grid" aria-label="Schedule summary">
        <KpiCard icon={<TrainFront />} title="Total Trains" value={formatNumber(kpis.totalTrains)} />
        <KpiCard icon={<MapPin />} title="Total Stations" value={formatNumber(kpis.totalStations)} />
        <KpiCard icon={<Clock3 />} title="Avg Journey Duration" value={kpis.averageJourneyLabel} />
        <KpiCard icon={<Route />} title="Total Routes" value={formatNumber(kpis.totalRoutes)} hint="Train and supplied route groups" />
      </section>

      <section className="chart-grid" aria-label="Schedule analytics charts">
        <ChartCard title="Journey Duration by Route Type">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={analytics.durationByCategory} margin={{ top: 16, right: 12, left: 0, bottom: 3 }}>
              <CartesianGrid stroke="#dce6f4" vertical={false} />
              <XAxis dataKey="label" tick={{ fill: "#132e59", fontSize: 12 }} axisLine={{ stroke: "#7387a2" }} tickLine={false} />
              <YAxis tick={{ fill: "#132e59", fontSize: 12 }} axisLine={false} tickLine={false} label={{ value: "Duration (Hours)", angle: -90, position: "insideLeft", fill: "#10254a", fontSize: 12 }} />
              <Tooltip formatter={(value) => [`${Number(value).toFixed(2)} hours`, "Average duration"]} />
              <Bar dataKey="averageHours" radius={[4, 4, 0, 0]} maxBarSize={62}>
                {analytics.durationByCategory.map((entry, index) => <Cell key={entry.category} fill={COLORS[index]} />)}
                <LabelList dataKey="averageHours" position="top" formatter={(value: number | string) => `${Number(value).toFixed(1)}h`} fill="#0b1c3d" fontSize={12} fontWeight={700} />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </ChartCard>

        <ChartCard title="Top 5 High-Traffic Stations">
          {analytics.topStations.length ? (
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={[...analytics.topStations].reverse()} layout="vertical" margin={{ top: 5, right: 32, left: 8, bottom: 3 }}>
                <CartesianGrid stroke="#dce6f4" horizontal={false} />
                <XAxis type="number" tick={{ fill: "#132e59", fontSize: 11 }} axisLine={{ stroke: "#7387a2" }} tickLine={false} />
                <YAxis type="category" dataKey="stationName" width={112} tick={{ fill: "#132e59", fontSize: 11 }} axisLine={false} tickLine={false} />
                <Tooltip formatter={(value) => [formatNumber(Number(value)), "Distinct trains"]} />
                <Bar dataKey="trainCount" fill="#2878e8" radius={[0, 4, 4, 0]} maxBarSize={30}>
                  <LabelList dataKey="trainCount" position="right" formatter={(value: number | string) => formatNumber(Number(value))} fill="#122449" fontSize={11} />
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : <EmptyPanel message="No station frequency data for this selection." />}
        </ChartCard>

        <ChartCard title="Train Distribution">
          <div className="donut-layout">
            <div className="donut-plot">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={analytics.trainDistribution} dataKey="count" nameKey="category" innerRadius="57%" outerRadius="82%" paddingAngle={1} stroke="white" strokeWidth={2}>
                    {analytics.trainDistribution.map((entry, index) => <Cell key={entry.category} fill={COLORS[index]} />)}
                  </Pie>
                  <Tooltip formatter={(value, _name, item) => [`${formatNumber(Number(value))} journeys (${Number(item.payload.percentage).toFixed(1)}%)`, item.payload.category]} />
                </PieChart>
              </ResponsiveContainer>
              <div className="donut-center">100%</div>
            </div>
            <div className="chart-legend">
              {analytics.trainDistribution.map((item, index) => (
                <div className="legend-row" key={item.category}>
                  <i style={{ backgroundColor: COLORS[index] }} />
                  <span>{item.category} Route</span>
                  <strong>{item.percentage.toFixed(1)}%</strong>
                </div>
              ))}
            </div>
          </div>
        </ChartCard>
      </section>

      <RouteSearch stations={stations} compact />

      <section className="bottom-grid">
        <article className="info-card insight-card">
          <h2><span className="bulb">💡</span> Key Insights</h2>
          <ul>
            {Object.values(analytics.insights).map((text) => <li key={text}><Check size={17} />{text}</li>)}
          </ul>
        </article>
        <article className="info-card project-card">
          <h2><span>🚀</span> About This Project</h2>
          <p>A comprehensive analysis of Indian train schedules with an interactive route enquiry system, built using Python, Pandas, and data visualization techniques.</p>
        </article>
        <aside className="python-card">
          <div className="python-brand">
            <img src="/images/python_brand.png" alt="Python logo" />
            <strong>Powered by Python</strong>
          </div>
          <span>Data&nbsp; • &nbsp;Analysis&nbsp; • &nbsp;Innovation</span>
        </aside>
      </section>
      <p className="metric-note">
        Average journey duration uses valid first-departure to final-arrival times, with midnight rollover. Route categories are analyst-defined: Short ≤ {analytics.durationThresholds.shortMaxHours}h, Medium ≤ {analytics.durationThresholds.mediumMaxHours}h, Long &gt; {analytics.durationThresholds.mediumMaxHours}h.
      </p>
    </div>
  );
}

function KpiCard({ icon, title, value, hint }: { icon: ReactNode; title: string; value: string; hint?: string }) {
  return (
    <article className="kpi-card">
      <div className="kpi-icon">{icon}</div>
      <div className="kpi-copy"><span>{title}</span><strong>{value}</strong>{hint && <small>{hint}</small>}</div>
    </article>
  );
}

function ChartCard({ title, children }: { title: string; children: ReactNode }) {
  return <article className="chart-card"><h2>{title}</h2><div className="chart-body">{children}</div></article>;
}

function RouteSearch({ stations, compact = false }: { stations: Station[]; compact?: boolean }) {
  const [source, setSource] = useState("");
  const [destination, setDestination] = useState("");
  const [result, setResult] = useState<RouteResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const choices = useMemo(
    () => stations.map((station) => ({ value: `${station.Station_Name} (${station.Station_Code})`, name: station.Station_Name, code: station.Station_Code })),
    [stations],
  );
  const resolveStation = (query: string) => {
    const normalized = query.trim().replace(/\s+/g, " ").toLocaleLowerCase();
    if (!normalized) return undefined;
    const matches = choices.filter((item) =>
      [item.value, item.name, item.code].some((value) => value.trim().replace(/\s+/g, " ").toLocaleLowerCase() === normalized),
    );
    return matches.length === 1 ? matches[0] : undefined;
  };
  const selectedSource = resolveStation(source);
  const selectedDestination = resolveStation(destination);
  const listId = compact ? "dashboard-station-options" : "route-page-station-options";

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setResult(null);
    if (!selectedSource || !selectedDestination) {
      setError("Enter an exact station name or code, or choose the full station name and code from the suggestions.");
      return;
    }
    if (selectedSource.code === selectedDestination.code) {
      setError("Source and destination must be different stations.");
      return;
    }
    setLoading(true);
    try {
      const params = new URLSearchParams({ source: selectedSource.code, destination: selectedDestination.code });
      setResult(await getJson<RouteResult>(`/api/routes?${params.toString()}`));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "The route search failed.");
    } finally {
      setLoading(false);
    }
  }

  const resultRows = result?.matches.slice(0, compact ? 4 : 50) ?? [];
  const isConnecting = result?.journeyType === "one-transfer";
  return (
    <section className={`route-card${compact ? " compact-route" : " full-route"}`}>
      <div className="route-heading"><TrainFront size={25} /><h2>Interactive Route Enquiry</h2></div>
      <div className="route-layout">
        <form className="route-form" onSubmit={submit}>
          <label htmlFor={`${listId}-source`}>Source Station</label>
          <input id={`${listId}-source`} list={listId} value={source} onChange={(event) => { setSource(event.target.value); setResult(null); setError(""); }} placeholder="Search by station name or code" required autoComplete="off" />
          <label htmlFor={`${listId}-destination`}>Destination Station</label>
          <input id={`${listId}-destination`} list={listId} value={destination} onChange={(event) => { setDestination(event.target.value); setResult(null); setError(""); }} placeholder="Search by station name or code" required autoComplete="off" />
          <datalist id={listId}>
            {choices.map((item) => <option key={item.value} value={item.value} />)}
          </datalist>
          <button className="primary-button search-button" type="submit" disabled={loading}>
            {loading ? <LoaderCircle className="spin" size={18} /> : <Search size={18} />}
            {loading ? "Searching schedule..." : "Find Routes"}
          </button>
          {error && <p className="inline-error" role="alert">{error}</p>}
        </form>

        <div className="route-results" aria-live="polite">
          {loading && <div className="result-placeholder"><LoaderCircle className="spin" /><strong>Checking train routes...</strong></div>}
          {!loading && !result && <div className="result-placeholder"><Search size={25} /><strong>Direct or one-transfer journeys</strong><span>Select stations and search the schedule.</span></div>}
          {!loading && result && (
            <>
              <div className={`results-heading${result.matchCount ? " success" : ""}`}>
                {result.matchCount ? <Check size={20} /> : <Info size={20} />}
                <strong>
                  {result.matchCount
                    ? `${isConnecting ? "Connecting Journeys Found" : "Direct Trains Found"}: ${formatNumber(result.matchCount)}`
                    : "No direct or one-transfer train found"}
                </strong>
                {!!result.matchCount && <button className="download-button" type="button" onClick={() => downloadRouteMatches(result.matches)}><ArrowDownToLine size={15} />Download CSV</button>}
              </div>
              {result.matchCount ? (
                <>
                  <div className="table-scroll">
                    <table>
                      <thead><tr><th>{isConnecting ? "Train Numbers" : "Train Number"}</th>{isConnecting && <th>Change At</th>}<th>Departure</th><th>Arrival</th><th>Duration</th><th>Route</th></tr></thead>
                      <tbody>
                        {resultRows.map((row, index) => (
                          <tr key={`${row.Train_No}-${row.Route_Number}-${index}`}>
                            <td>{row.Train_No}</td>
                            {isConnecting && <td>{row.Transfer_Station ?? "Unavailable"}{row.Connection_Wait && <small className="connection-wait">Wait {row.Connection_Wait}</small>}</td>}
                            <td>{row.Departure_Time ?? "Unavailable"}</td><td>{row.Arrival_Time ?? "Unavailable"}</td><td>{row.Estimated_Duration ?? "Unavailable"}</td>
                            <td className="route-sequence" title={row.Route_Sequence}>{row.Route_Sequence}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {result.matchCount > resultRows.length && <small className="results-note">Showing {resultRows.length} of {formatNumber(result.matchCount)} matches. Download the CSV to export all matches.</small>}
                  {isConnecting && <small className="results-note">Times are schedule estimates; service dates and frequency are not supplied, so confirm the connection before travel.</small>}
                </>
              ) : <p className="no-results">The supplied timetable has no direct train or one-transfer journey for this station pair. Try another pair.</p>}
            </>
          )}
        </div>
        <figure className="route-photo">
          <img src="/images/train_route.png" alt="Indian electric passenger locomotive" />
          <figcaption>Travel Smart, Travel Better</figcaption>
        </figure>
      </div>
      <p className="route-disclaimer">Matches use the supplied station sequence (SN) and do not represent live running status.</p>
    </section>
  );
}

function RoutePage({ stations }: { stations: Station[] }) {
  return <div className="page-content"><PageHeading title="Route Enquiry" subtitle="Search direct trains and journeys with one transfer in the supplied schedule." /><RouteSearch stations={stations} /></div>;
}

function downloadRouteMatches(matches: RouteMatch[]) {
  if (!matches.length) return;
  const columns = Object.keys(matches[0]) as (keyof RouteMatch)[];
  const escapeCell = (value: unknown) => `"${String(value ?? "").replaceAll('"', '""')}"`;
  const csv = [columns.join(","), ...matches.map((row) => columns.map((column) => escapeCell(row[column])).join(","))].join("\r\n");
  const url = URL.createObjectURL(new Blob([csv], { type: "text/csv;charset=utf-8" }));
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = "route-enquiry-matches.csv";
  anchor.click();
  URL.revokeObjectURL(url);
}

function DownloadButton({ report, label, filters }: { report: string; label: string; filters?: Filters }) {
  const url = `/api/download?${new URLSearchParams({ report, ...(filters ? Object.fromEntries(Object.entries(filters).filter(([, value]) => value)) : {}) }).toString()}`;
  return <a className="download-button" href={url}><ArrowDownToLine size={15} />{label}</a>;
}

function ReportsPage({ reports, loading, filters, stations }: { reports: Reports | null; loading: boolean; filters: Filters; stations: Station[] }) {
  const [activeLevel, setActiveLevel] = useState(1);
  if (loading && !reports) return <div className="page-content"><PageHeading title="Analysis Reports" subtitle="The six analysis levels, calculated from the selected schedule." /><LoadingPanel /></div>;
  if (!reports) return <div className="page-content"><PageHeading title="Analysis Reports" subtitle="The six analysis levels, calculated from the selected schedule." /><EmptyPanel message="Report data could not be loaded." /></div>;

  const levelTitles = ["Dataset Review", "Data Processing", "Data Quality", "Basic Analysis", "Advanced Analysis", "Route Enquiry"];
  return (
    <div className="page-content">
      <PageHeading title="Analysis Reports" subtitle="The six analysis levels, calculated from the selected schedule." />
      <div className="report-summary">
        <MetricTile label="Dataset rows" value={formatNumber(reports.dataset.rows)} />
        <MetricTile label="Dataset fields" value={formatNumber(reports.dataset.columns)} />
        <MetricTile label="Filtered records" value={formatNumber(reports.dataset.filteredRows)} />
        <MetricTile label="Train/route groups" value={formatNumber(reports.level1.trainRouteGroups)} />
      </div>
      <div className="report-tabs" role="tablist" aria-label="Internship analysis levels">
        {levelTitles.map((title, index) => <button key={title} type="button" role="tab" aria-selected={activeLevel === index + 1} className={activeLevel === index + 1 ? "selected" : ""} onClick={() => setActiveLevel(index + 1)}>Level {index + 1}<span>{title}</span></button>)}
      </div>
      <section className="report-panel">
        {activeLevel === 1 && <>
          <ReportHeader title="Level 1 – Dataset Review" description={`${reports.dataset.rows.toLocaleString()} source rows and ${reports.dataset.columns} fields. Train overview is grouped by Train_No and Route_Number where available.`} download={<DownloadButton report="train-overview" filters={filters} label="Download train overview" />} />
          <p className="field-list"><strong>Dataset columns:</strong> {reports.dataset.columnNames.join(" · ")}</p>
          <DataTable rows={reports.level1.trainOverview} empty="No train groups in the current selection." />
          <p className="results-note">Showing up to 100 of {formatNumber(reports.level1.totalTrainOverviewRows)} train/route groups.</p>
        </>}
        {activeLevel === 2 && <>
          <ReportHeader title="Level 2 – Data Processing" description={`Valid endpoint durations: ${formatNumber(reports.level2.validDurationCount)} / ${formatNumber(reports.level2.journeyCount)}. Durations use first departure to final arrival with midnight rollover.`} download={<DownloadButton report="journeys" filters={filters} label="Download journey durations" />} />
          <p className="field-list">Analyst-defined categories: Short ≤ {reports.level2.thresholds.shortMaxHours} hours; Medium ≤ {reports.level2.thresholds.mediumMaxHours} hours; Long &gt; {reports.level2.thresholds.mediumMaxHours} hours.</p>
          <DataTable rows={reports.level2.journeys} empty="No journey groups available." />
          <p className="results-note">Showing up to 100 of {formatNumber(reports.level2.totalJourneyRows)} train/route journeys.</p>
        </>}
        {activeLevel === 3 && <>
          <ReportHeader title="Level 3 – Data Quality" description="Missing cells, duplicate records, and time-format checks for the selected schedule rows." download={<DownloadButton report="schedule" filters={filters} label="Download checked schedule" />} />
          <div className="report-summary compact-summary">
            <MetricTile label="Duplicate rows" value={formatNumber(reports.level3.duplicateRows)} />
            <MetricTile label="Missing time cells" value={formatNumber(reports.level3.missingTimeCells)} />
            <MetricTile label="Invalid time cells" value={formatNumber(reports.level3.invalidTimeCells)} />
          </div>
          <DataTable rows={Object.entries(reports.level3.missingValues).map(([field, missing]) => ({ Field: field, "Missing values": missing }))} empty="No fields found." />
        </>}
        {activeLevel === 4 && <>
          <ReportHeader title="Level 4 – Basic Analysis" description="Distinct train frequency by station and mean valid journey duration by analytical category." download={<DownloadButton report="stations" filters={filters} label="Download station frequency" />} />
          <DurationSummary rows={reports.level4.journeyDurationsByCategory} />
          <DataTable rows={reports.level4.topStations} empty="No station frequency data." />
        </>}
        {activeLevel === 5 && <>
          <ReportHeader title="Level 5 – Advanced Analysis" description="Station/route and station/duration cross-tabs plus a bounded station/train presence pivot (top 20). Route_Number is constant in the inspected source." download={<DownloadButton report="stations" filters={filters} label="Download station analysis" />} />
          <h3 className="table-heading">Route distribution</h3><DataTable rows={reports.level5.routeDistribution} empty="No route numbers available." />
          <h3 className="table-heading">Station and route cross-tab</h3><DataTable rows={reports.level5.stationRouteCrosstab} empty="No route cross-tab data." />
          <h3 className="table-heading">Station and duration-category cross-tab</h3><DataTable rows={reports.level5.stationDurationCrosstab} empty="No category cross-tab data." />
          <h3 className="table-heading">Station/train presence pivot</h3><DataTable rows={reports.level5.stationTrainPivot} empty="No station/train combinations." />
        </>}
        {activeLevel === 6 && <>
          <ReportHeader title="Level 6 – Direct Route Enquiry" description={reports.level6.note} />
          <p className="field-list">Stations available in the filtered schedule: {formatNumber(reports.level6.stationCount)}. Route search validates both selected station codes and the SN ordering.</p>
          <RouteSearch stations={stations} />
        </>}
      </section>
    </div>
  );
}

function ReportHeader({ title, description, download }: { title: string; description: string; download?: ReactNode }) {
  return <div className="report-header"><div><h2>{title}</h2><p>{description}</p></div>{download}</div>;
}

function MetricTile({ label, value }: { label: string; value: string }) {
  return <div className="metric-tile"><span>{label}</span><strong>{value}</strong></div>;
}

function DataTable({ rows, empty }: { rows: ReportSection[]; empty: string }) {
  if (!rows.length) return <EmptyPanel message={empty} />;
  const columns = [...new Set(rows.flatMap((row) => Object.keys(row)))];
  return (
    <div className="table-scroll report-table">
      <table>
        <thead><tr>{columns.map((column) => <th key={column}>{column.replaceAll("_", " ")}</th>)}</tr></thead>
        <tbody>{rows.map((row, index) => <tr key={index}>{columns.map((column) => <td key={column}>{formatCell(row[column])}</td>)}</tr>)}</tbody>
      </table>
    </div>
  );
}

function formatCell(value: unknown): string {
  if (value === null || value === undefined || value === "") return "—";
  if (typeof value === "number") return Number.isInteger(value) ? formatNumber(value) : value.toFixed(2);
  return String(value);
}

function DurationSummary({ rows }: { rows: Analytics["durationByCategory"] }) {
  return <div className="duration-summary">{rows.map((row, index) => <div key={row.category}><i style={{ backgroundColor: COLORS[index] }} /><span>{row.label}</span><strong>{row.averageHours.toFixed(2)} h</strong><small>{formatNumber(row.journeyCount)} journeys</small></div>)}</div>;
}

function AboutPage() {
  const levels = [
    ["Level 1", "Dataset Review", "Inspect dimensions, schema, train endpoints, and station records."],
    ["Level 2", "Data Processing", "Normalize schedule times and calculate endpoint durations with overnight handling."],
    ["Level 3", "Data Quality", "Audit missing values, exact duplicates, time values, and station ordering."],
    ["Level 4", "Basic Analysis", "Compare journey duration categories and station frequency."],
    ["Level 5", "Advanced Analysis", "Build station/train pivots and route/duration cross-tabs."],
    ["Level 6", "Direct Route Enquiry", "Find source-to-destination services within the same train and route group."],
  ];
  return (
    <div className="page-content">
      <PageHeading title="About This Project" subtitle="Train Schedule Analysis & Interactive Route Enquiry System" />
      <section className="about-card">
        <div className="about-intro"><TrainFront size={34} /><div><h2>Train Schedule Analytics</h2><p>Explore a verified railway timetable through data analysis, interactive visualizations, and direct route search.</p></div></div>
        <div className="about-meta"><div><span>Project by</span><strong>Ramya Abothula</strong></div><div><span>Data source</span><strong>data/raw/Dataset1.csv</strong></div><div><span>Observed dimensions</span><strong>186,074 rows × 12 fields</strong></div></div>
        <h3>Six analysis levels</h3>
        <div className="level-grid">{levels.map(([level, title, description]) => <article key={level}><span>{level}</span><h4>{title}</h4><p>{description}</p></article>)}</div>
        <h3>Methodology and technologies</h3>
        <p>Python and Pandas calculate all metrics from the supplied timetable. React and TypeScript provide the responsive user interface; Recharts renders interactive charts. Schedule categories use documented analyst-defined duration thresholds and are not official railway classes. The application does not provide live train status or invent train names.</p>
        <div className="tech-tags"><span>Python</span><span>Pandas</span><span>NumPy</span><span>React</span><span>TypeScript</span><span>Recharts</span><span>Vercel Functions</span></div>
      </section>
    </div>
  );
}

function PageHeading({ title, subtitle }: { title: string; subtitle: string }) {
  return <div className="page-heading"><h2>{title}</h2><p>{subtitle}</p></div>;
}

function LoadingPanel() {
  return <div className="loading-panel"><LoaderCircle className="spin" size={28} /><span>Loading schedule analysis...</span></div>;
}

function EmptyPanel({ message }: { message: string }) {
  return <div className="empty-panel"><Info size={20} /><span>{message}</span></div>;
}

export default App;
