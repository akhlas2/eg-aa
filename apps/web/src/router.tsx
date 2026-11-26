import { createBrowserRouter } from 'react-router';
import { Layout } from './Layout';
import { MeterPointsPage } from './pages/MeterPointsPage';
import { PlaceholderPage } from './pages/PlaceholderPage';

// Pages with charts load on demand, so the chart library is not part of the first download.
export const router = createBrowserRouter([
  {
    element: <Layout />,
    children: [
      {
        index: true,
        lazy: async () => ({ Component: (await import('./pages/OverviewPage')).OverviewPage }),
      },
      {
        path: 'balance',
        lazy: async () => ({ Component: (await import('./pages/BalancePage')).BalancePage }),
      },
      {
        path: 'profiles',
        lazy: async () => ({ Component: (await import('./pages/ProfilesPage')).ProfilesPage }),
      },
      {
        path: 'data-quality',
        lazy: async () => ({
          Component: (await import('./pages/DataQualityPage')).DataQualityPage,
        }),
      },
      { path: 'meter-points', element: <MeterPointsPage /> },
      {
        path: 'trading',
        element: (
          <PlaceholderPage
            title="Forecast and trading"
            step="step 5–6"
            text="Forecast for the next delivery day, submitted position and trade result."
          />
        ),
      },
    ],
  },
]);
