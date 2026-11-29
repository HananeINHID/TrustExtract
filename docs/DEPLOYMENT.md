# Deployment

The team deployed the React application to [Firebase Hosting](https://trustextract.web.app) and reports a successful manual hybrid test. [firebase.json](../firebase.json) serves `frontend/dist` and rewrites SPA paths to `/index.html`.

## Hosting release

From the repository root, a maintainer with access to the `trustextract` Firebase project can build and deploy the Hosting target. Configure production Web SDK values and the reCAPTCHA Enterprise site key before building. Keep the App Check debug flag disabled. See [Firebase setup](FIREBASE_SETUP.md).

```sh
npm --prefix frontend ci
npm --prefix frontend run build
firebase deploy --only hosting --project trustextract
```

These commands require the Firebase CLI and an authorized Firebase login. The Hosting target serves static assets. The Python companion and model run on the user’s device. The [academic extraction API](../cloud-ai/README.md) is a separate evaluation service.
