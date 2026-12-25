import { createRouter, createWebHistory } from 'vue-router';
const EventView = () => import('./views/EventView.vue');
const MonthlyView = () => import('./views/MonthlyView.vue');
const PlayerSearchView = () => import('./views/PlayerSearchView.vue');
const NotFoundView = () => import('./views/NotFoundView.vue');

const routes = [
  {
    path: '/',
    name: 'Home',
    component: EventView,
  },
  {
    path: '/:eventId(\\d+)',
    name: 'Event',
    component: EventView,
    props: true,
  },
  {
    path: '/monthly/:monthlyId(\\d+)?',
    name: 'Monthly',
    component: MonthlyView,
    props: true,
  },
  {
    path: '/player',
    name: 'Player',
    component: PlayerSearchView,
  },
  {
    path: '/player/:uid',
    name: 'PlayerDetail',
    component: PlayerSearchView,
    props: true,
  },
  {
    path: '/page/404',
    name: 'NotFound',
    component: NotFoundView,
  },
  {
    path: '/:catchAll(.*)',
    redirect: { name: 'NotFound' },
  },
];

const router = createRouter({
  history: createWebHistory(),
  routes,
});

export default router;
