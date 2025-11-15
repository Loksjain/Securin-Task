import { useEffect, useMemo, useState } from 'react';
import type { CSSProperties } from 'react';

type Operator = '<' | '<=' | '=' | '>' | '>=' | '';

interface Recipe {
  id: number;
  source_id?: string;
  title?: string;
  cuisine?: string;
  rating?: number | null;
  prep_time?: number | null;
  cook_time?: number | null;
  total_time?: number | null;
  description?: string | null;
  nutrients?: Record<string, string | number | null>;
  calories?: number | null;
  serves?: string | null;
  serves_count?: number | null;
  url?: string | null;
  ingredients?: string[];
  instructions?: string[];
}

interface ApiResponse {
  page: number;
  limit: number;
  total: number;
  data: Recipe[];
}

const LIMIT_OPTIONS = [15, 25, 50];
const OPERATORS: Operator[] = ['', '<', '<=', '=', '>', '>='];
const API_BASE = import.meta.env.VITE_API_BASE ?? 'http://127.0.0.1:8000/api';

const NUTRITION_FIELDS: Array<[string, string]> = [
  ['calories', 'Calories'],
  ['carbohydrateContent', 'Carbohydrates'],
  ['cholesterolContent', 'Cholesterol'],
  ['fiberContent', 'Fiber'],
  ['proteinContent', 'Protein'],
  ['saturatedFatContent', 'Saturated Fat'],
  ['sodiumContent', 'Sodium'],
  ['sugarContent', 'Sugar'],
  ['fatContent', 'Fat'],
  ['unsaturatedFatContent', 'Unsaturated Fat'],
];

function useDebounce<T>(value: T, delay = 400) {
  const [debounced, setDebounced] = useState(value);

  useEffect(() => {
    const timer = setTimeout(() => setDebounced(value), delay);
    return () => clearTimeout(timer);
  }, [value, delay]);

  return debounced;
}

const formatMinutes = (value?: number | null) => {
  if (value === null || value === undefined || Number.isNaN(value)) {
    return 'N/A';
  }
  return `${Math.round(value)}`;
};

const formatServes = (recipe: Recipe) => {
  if (recipe.serves && recipe.serves.trim().length > 0) {
    return recipe.serves;
  }
  if (typeof recipe.serves_count === 'number') {
    return `${recipe.serves_count} servings`;
  }
  return 'N/A';
};

const hasValue = (value?: string | null) => Boolean(value && value.trim().length > 0);

function App() {
  const [recipes, setRecipes] = useState<Recipe[]>([]);
  const [selectedRecipe, setSelectedRecipe] = useState<Recipe | null>(null);
  const [page, setPage] = useState(1);
  const [limit, setLimit] = useState(LIMIT_OPTIONS[0]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [titleFilter, setTitleFilter] = useState('');
  const [cuisineFilter, setCuisineFilter] = useState('');

  const [ratingOperator, setRatingOperator] = useState<Operator>('');
  const [ratingValue, setRatingValue] = useState('');

  const [timeOperator, setTimeOperator] = useState<Operator>('');
  const [timeValue, setTimeValue] = useState('');

  const [calorieOperator, setCalorieOperator] = useState<Operator>('');
  const [calorieValue, setCalorieValue] = useState('');

  const debouncedTitle = useDebounce(titleFilter);
  const debouncedCuisine = useDebounce(cuisineFilter);
  const debouncedRatingValue = useDebounce(ratingValue);
  const debouncedTimeValue = useDebounce(timeValue);
  const debouncedCalorieValue = useDebounce(calorieValue);

  const hasFilters = useMemo(() => {
    return (
      hasValue(debouncedTitle) ||
      hasValue(debouncedCuisine) ||
      (ratingOperator && hasValue(debouncedRatingValue)) ||
      (timeOperator && hasValue(debouncedTimeValue)) ||
      (calorieOperator && hasValue(debouncedCalorieValue))
    );
  }, [
    debouncedTitle,
    debouncedCuisine,
    ratingOperator,
    debouncedRatingValue,
    timeOperator,
    debouncedTimeValue,
    calorieOperator,
    debouncedCalorieValue,
  ]);

  const totalPages = useMemo(() => Math.max(1, Math.ceil(total / limit)), [total, limit]);

  useEffect(() => {
    setPage(1);
  }, [
    debouncedTitle,
    debouncedCuisine,
    ratingOperator,
    debouncedRatingValue,
    timeOperator,
    debouncedTimeValue,
    calorieOperator,
    debouncedCalorieValue,
    limit,
  ]);

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams();
    params.set('page', page.toString());
    params.set('limit', limit.toString());

    if (hasValue(debouncedTitle)) {
      params.set('title', debouncedTitle.trim());
    }
    if (hasValue(debouncedCuisine)) {
      params.set('cuisine', debouncedCuisine.trim());
    }
    if (ratingOperator && hasValue(debouncedRatingValue)) {
      params.set('rating', `${ratingOperator}${debouncedRatingValue.trim()}`);
    }
    if (timeOperator && hasValue(debouncedTimeValue)) {
      params.set('total_time', `${timeOperator}${debouncedTimeValue.trim()}`);
    }
    if (calorieOperator && hasValue(debouncedCalorieValue)) {
      params.set('calories', `${calorieOperator}${debouncedCalorieValue.trim()}`);
    }

    const endpoint = hasFilters ? 'recipes/search' : 'recipes';
    const url = `${API_BASE}/${endpoint}?${params.toString()}`;

    async function load() {
      try {
        setLoading(true);
        setError(null);
        const response = await fetch(url, { signal: controller.signal });
        if (!response.ok) {
          throw new Error(`Request failed with status ${response.status}`);
        }
        const json = (await response.json()) as ApiResponse;
        setRecipes(Array.isArray(json.data) ? json.data : []);
        setTotal(typeof json.total === 'number' ? json.total : 0);
        if (typeof json.page === 'number' && json.page !== page) {
          setPage(json.page);
        }
        if (typeof json.limit === 'number' && json.limit !== limit) {
          setLimit(json.limit);
        }
      } catch (fetchError) {
        if ((fetchError as Error).name === 'AbortError') {
          return;
        }
        setError((fetchError as Error).message || 'Failed to load recipes.');
        setRecipes([]);
        setTotal(0);
      } finally {
        setLoading(false);
      }
    }

    load();
    return () => controller.abort();
  }, [
    page,
    limit,
    debouncedTitle,
    debouncedCuisine,
    ratingOperator,
    debouncedRatingValue,
    timeOperator,
    debouncedTimeValue,
    calorieOperator,
    debouncedCalorieValue,
    hasFilters,
  ]);

  useEffect(() => {
    if (!selectedRecipe) {
      return;
    }
    const handleKey = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setSelectedRecipe(null);
      }
    };
    window.addEventListener('keydown', handleKey);
    return () => window.removeEventListener('keydown', handleKey);
  }, [selectedRecipe]);

  const isPrevDisabled = page <= 1 || loading;
  const isNextDisabled = page >= totalPages || loading;
  const showEmptyState = !loading && recipes.length === 0;

  const emptyMessage = error
    ? error
    : hasFilters
      ? 'No recipes match the current filters.'
      : 'No recipes available yet.';

  const handleRowActivate = (recipe: Recipe) => {
    setSelectedRecipe(recipe);
  };

  const closeDrawer = () => setSelectedRecipe(null);

  return (
    <div className="app-shell">
      <header className="app-header">
        <h1>Recipe Explorer</h1>
        <p>Browse, filter, and inspect recipes sourced from the dataset-backed API.</p>
      </header>

      <main className="app-main">
        <section className="controls">
          <div className="control-block">
            <label htmlFor="limit-select">Results per page</label>
            <select
              id="limit-select"
              value={limit}
              onChange={(event) => setLimit(Number(event.target.value))}
            >
              {LIMIT_OPTIONS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </div>

          <div className="control-block">
            <label htmlFor="calorie-operator">Calories filter</label>
            <div className="filter-group">
              <select
                id="calorie-operator"
                value={calorieOperator}
                onChange={(event) => setCalorieOperator(event.target.value as Operator)}
              >
                {OPERATORS.map((op) => (
                  <option key={op} value={op}>
                    {op || '--'}
                  </option>
                ))}
              </select>
              <input
                id="calorie-value"
                type="number"
                min={0}
                value={calorieValue}
                onChange={(event) => setCalorieValue(event.target.value)}
                placeholder="e.g. 400"
              />
            </div>
          </div>

          <div className="pagination-buttons">
            <button type="button" onClick={() => setPage((prev) => Math.max(1, prev - 1))} disabled={isPrevDisabled}>
              Previous
            </button>
            <div className="pagination-info">
              Page {page} of {totalPages} ({total} recipes)
            </div>
            <button
              type="button"
              onClick={() => setPage((prev) => Math.min(totalPages, prev + 1))}
              disabled={isNextDisabled}
            >
              Next
            </button>
          </div>
        </section>

        <section className="table-wrapper">
          <table>
            <thead>
              <tr>
                <th className="title-col">Title</th>
                <th>Cuisine</th>
                <th>Rating</th>
                <th>Total Time (min)</th>
                <th>Serves</th>
              </tr>
              <tr className="filters">
                <th>
                  <input
                    type="text"
                    value={titleFilter}
                    onChange={(event) => setTitleFilter(event.target.value)}
                    placeholder="Filter title"
                  />
                </th>
                <th>
                  <input
                    type="text"
                    value={cuisineFilter}
                    onChange={(event) => setCuisineFilter(event.target.value)}
                    placeholder="Filter cuisine"
                  />
                </th>
                <th>
                  <div className="filter-group">
                    <select
                      value={ratingOperator}
                      onChange={(event) => setRatingOperator(event.target.value as Operator)}
                    >
                      {OPERATORS.map((op) => (
                        <option key={op} value={op}>
                          {op || '--'}
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      min={0}
                      max={5}
                      step={0.1}
                      value={ratingValue}
                      onChange={(event) => setRatingValue(event.target.value)}
                      placeholder="e.g. 4.5"
                    />
                  </div>
                </th>
                <th>
                  <div className="filter-group">
                    <select value={timeOperator} onChange={(event) => setTimeOperator(event.target.value as Operator)}>
                      {OPERATORS.map((op) => (
                        <option key={op} value={op}>
                          {op || '--'}
                        </option>
                      ))}
                    </select>
                    <input
                      type="number"
                      min={0}
                      value={timeValue}
                      onChange={(event) => setTimeValue(event.target.value)}
                      placeholder="Minutes"
                    />
                  </div>
                </th>
                <th>
                  <span className="hint">Serves info only</span>
                </th>
              </tr>
            </thead>
            <tbody>
              {recipes.map((recipe) => {
                const ratingRaw = typeof recipe.rating === 'number' ? recipe.rating : null;
                const ratingClamped =
                  ratingRaw === null ? null : Math.max(0, Math.min(5, Number.isFinite(ratingRaw) ? ratingRaw : 0));
                return (
                  <tr
                    key={recipe.id}
                    tabIndex={0}
                    onClick={() => handleRowActivate(recipe)}
                    onKeyDown={(event) => {
                      if (event.key === 'Enter' || event.key === ' ') {
                        event.preventDefault();
                        handleRowActivate(recipe);
                      }
                    }}
                  >
                    <td title={recipe.title || 'Untitled recipe'}>{recipe.title ?? 'Untitled recipe'}</td>
                    <td>{recipe.cuisine ?? 'N/A'}</td>
                    <td>
                      {ratingClamped === null ? (
                        <span className="rating">N/A</span>
                      ) : (
                        <span className="rating">
                          <span
                            className="stars"
                            style={{ '--rating': ratingClamped.toString() } as CSSProperties}
                          />
                          <span className="value">{ratingRaw?.toFixed(1)}</span>
                        </span>
                      )}
                    </td>
                    <td>{formatMinutes(recipe.total_time)}</td>
                    <td>{formatServes(recipe)}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>

          {loading && (
            <div className="status-banner" role="status">
              Loading recipes…
            </div>
          )}

          {showEmptyState && (
            <div className="empty-state">
              <h2>No recipes found</h2>
              <p>{emptyMessage}</p>
            </div>
          )}
        </section>
      </main>

      {selectedRecipe && (
        <div
          className="drawer-overlay"
          role="presentation"
          onClick={(event) => {
            if (event.target === event.currentTarget) {
              closeDrawer();
            }
          }}
        >
          <aside className="drawer" aria-modal="true" role="dialog">
            <button className="close-button" type="button" onClick={closeDrawer} aria-label="Close details">
              ×
            </button>
            <header className="drawer-header">
              <h2>{selectedRecipe.title ?? 'Untitled recipe'}</h2>
              {selectedRecipe.cuisine && <p className="drawer-subtitle">{selectedRecipe.cuisine}</p>}
            </header>

            <section className="drawer-section">
              <h3>Description</h3>
              <p className="drawer-description">
                {hasValue(selectedRecipe.description) ? selectedRecipe.description : 'No description provided.'}
              </p>
            </section>

            <section className="drawer-section">
              <details open>
                <summary>Total Time: {formatMinutes(selectedRecipe.total_time)} minutes</summary>
                <ul className="time-breakdown">
                  <li>Prep Time: {formatMinutes(selectedRecipe.prep_time)} minutes</li>
                  <li>Cook Time: {formatMinutes(selectedRecipe.cook_time)} minutes</li>
                </ul>
              </details>
            </section>

            <section className="drawer-section">
              <h3>Nutrition</h3>
              <table className="nutrition-table">
                <tbody>
                  {NUTRITION_FIELDS.map(([key, label]) => {
                    const value = selectedRecipe.nutrients?.[key];
                    return (
                      <tr key={key}>
                        <th>{label}</th>
                        <td>{value ?? 'N/A'}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </section>
          </aside>
        </div>
      )}
    </div>
  );
}

export default App;
