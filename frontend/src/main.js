import { createApp } from "vue";
import ElementPlus from "element-plus";
import "element-plus/dist/index.css";
import axios from "axios";
import App from "./App.vue";

axios.defaults.baseURL = "";

const app = createApp(App);
app.use(ElementPlus);
app.config.globalProperties.$axios = axios;
app.mount("#app");