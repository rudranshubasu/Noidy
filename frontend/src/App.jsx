import { BrowserRouter, Routes, Route } from "react-router-dom"
import ChatPage from "./pages/ChatPage"
import SettingsPage from "./pages/SettingsPage"

export default function App() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<ChatPage />} />
        <Route path="/settings" element={<SettingsPage />} />
      </Routes>
    </BrowserRouter>
  )
}
