import type { LucideIcon } from 'lucide-react';

export interface NavItem {
  label: string;
  icon: LucideIcon;
  /** Route path; Phase 1 renders a "coming in later phase" page for all of these. */
  path: string;
  /** Which phase this module arrives in, shown as a badge. */
  phase?: number;
}

export const NAV_SECTIONS: { title: string; items: NavItem[] }[] = [
  {
    title: 'Overview',
    items: [{ label: 'Project Status', icon: LayoutDashboard, path: '/', phase: 1 }],
  },
  {
    title: 'Operations',
    items: [
      { label: 'Drivers', icon: Users, path: '/drivers', phase: 3 },
      { label: 'Vehicles', icon: Truck, path: '/vehicles', phase: 4 },
      { label: 'Journeys', icon: Route, path: '/journeys', phase: 5 },
    ],
  },
  {
    title: 'Monitoring',
    items: [
      { label: 'Hardware', icon: Cpu, path: '/hardware', phase: 6 },
      { label: 'GPS Tracking', icon: Satellite, path: '/gps', phase: 8 },
      { label: 'AI Camera', icon: Camera, path: '/camera', phase: 9 },
      { label: 'Alerts', icon: Bell, path: '/alerts', phase: 11 },
    ],
  },
  {
    title: 'Management',
    items: [
      { label: 'Violations', icon: ShieldAlert, path: '/violations', phase: 12 },
      { label: 'Reports', icon: FileText, path: '/reports', phase: 14 },
      { label: 'Sharing', icon: Share2, path: '/sharing', phase: 15 },
    ],
  },
];

import { Bell, Camera, Cpu, FileText, LayoutDashboard, Route, Satellite, Share2, ShieldAlert, Truck, Users } from 'lucide-react';
