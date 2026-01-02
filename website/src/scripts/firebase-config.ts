// Import the functions you need from the SDKs you need
import { initializeApp } from "firebase/app";
import { getAuth } from "firebase/auth";

// Your web app's Firebase configuration
// For Firebase JS SDK v7.20.0 and later, measurementId is optional
const firebaseConfig = {
  apiKey: "AIzaSyBvJoAC9igB5Z774ctvPG_2biaMq5hE0WM",
  authDomain: "infs3208-project-3712e.firebaseapp.com",
  projectId: "infs3208-project-3712e",
  storageBucket: "infs3208-project-3712e.firebasestorage.app",
  messagingSenderId: "977462142485",
  appId: "1:977462142485:web:99216b5f2542501430901c",
  measurementId: "G-GBHJW1BVLY"
};

// Initialize Firebase
export const app = initializeApp(firebaseConfig);
export const auth = getAuth(app);
