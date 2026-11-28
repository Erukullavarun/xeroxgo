import React from 'react';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { CustomerUploadPage } from './pages/CustomerUploadPage';
import { OrderTrackingPage } from './pages/OrderTrackingPage';
import { TvDisplayPage } from './pages/TvDisplayPage';
import { AdminDashboardPage } from './pages/AdminDashboardPage';

export const App: React.FC = () => {
  return (
    <BrowserRouter>
      <Routes>
        {/* Customer Self-Service Direct Homepage */}
        <Route path="/" element={<CustomerUploadPage />} />

        {/* Customer Order & Token Tracking */}
        <Route path="/track/:orderId" element={<OrderTrackingPage />} />

        {/* In-Shop TV Display Queue Board */}
        <Route path="/tv" element={<TvDisplayPage />} />

        {/* Restricted Maintenance Console */}
        <Route path="/admin" element={<AdminDashboardPage />} />
        <Route path="/maintenance" element={<AdminDashboardPage />} />

        {/* Fallback to Customer Homepage */}
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
};

export default App;
