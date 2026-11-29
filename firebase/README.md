# Firebase configuration

The hosted workflow uses Firebase Hosting, Firebase AI Logic with the Gemini Developer API, and App Check with reCAPTCHA Enterprise. See [Firebase setup](../docs/FIREBASE_SETUP.md) for development and production configuration and the [deployment guide](../docs/DEPLOYMENT.md) for SPA hosting.

The Firestore and Storage rules and indexes in this directory are referenced by [firebase.json](../firebase.json), which also configures Auth, Firestore, Storage, and Hosting emulators. The hosted document workflow holds case data in memory and exports files locally.
