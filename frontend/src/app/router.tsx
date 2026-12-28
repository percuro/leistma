import { createBrowserRouter, Navigate } from 'react-router-dom';
import { AppLayout } from '../components/AppLayout';
import { Loading, PageFailed } from '../components/Status';
import { TodayPage } from '../pages/TodayPage';
import { lazyPage } from './lazy';
import { takeConnectRequest } from '../lib/connect';
import { takeEntryMarks } from '../lib/entry';

// Today is what people open, so it is in the main chunk. Every other page is its own chunk,
// loaded on first use; the service worker precaches all of them.
const page = {
  invite: lazyPage(() => import('../pages/InvitePage'), (m) => m.InvitePage),
  register: lazyPage(() => import('../pages/RegisterPage'), (m) => m.RegisterPage),
  forgotPassword: lazyPage(() => import('../pages/ForgotPasswordPage'), (m) => m.ForgotPasswordPage),
  bookings: lazyPage(() => import('../pages/BookingsPage'), (m) => m.BookingsPage),
  fixed: lazyPage(() => import('../pages/FixedPage'), (m) => m.FixedPage),
  wealth: lazyPage(() => import('../pages/WealthPage'), (m) => m.WealthPage),
  pension: lazyPage(() => import('../pages/PensionPage'), (m) => m.PensionPage),
  profile: lazyPage(() => import('../pages/ProfilePage'), (m) => m.ProfilePage),
  admin: lazyPage(() => import('../pages/AdminPage'), (m) => m.AdminPage),
  connect: lazyPage(() => import('../pages/ConnectPage'), (m) => m.ConnectPage),
};

// Pages without the app's frame: one-time links (token in the fragment) and registration
const standalone = { HydrateFallback: Loading, errorElement: <PageFailed /> };

// Before the router reads the address
takeEntryMarks();
// …and what the overview asks for when it wants to be connected (lib/connect.ts)
takeConnectRequest();

export const router = createBrowserRouter([
  { path: '/invite', lazy: page.invite, ...standalone },
  { path: '/register', lazy: page.register, ...standalone },
  { path: '/forgot-password', lazy: page.forgotPassword, ...standalone },
  {
    path: '/',
    element: <AppLayout />,
    HydrateFallback: Loading,
    children: [
      {
        // A page that fails to load shows inside the frame, with the navigation still there
        errorElement: <PageFailed />,
        children: [
          { index: true, element: <TodayPage /> },
          { path: 'today', element: <Navigate to="/" replace /> },
          { path: 'bookings', lazy: page.bookings },
          { path: 'fixed', lazy: page.fixed },
          { path: 'wealth', lazy: page.wealth },
          { path: 'pension', lazy: page.pension },
          { path: 'profile', lazy: page.profile },
          { path: 'admin', lazy: page.admin },
          { path: 'connect', lazy: page.connect },
          { path: '*', element: <Navigate to="/" replace /> },
        ],
      },
    ],
  },
]);
