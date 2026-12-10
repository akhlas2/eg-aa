import { createBrowserRouter } from 'react-router';
import { Layout } from './Layout';
import { MeterPointsPage } from './pages/MeterPointsPage';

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
        lazy: async () => ({ Component: (await import('./pages/TradingPage')).TradingPage }),
      },
    ],
  },
]);
