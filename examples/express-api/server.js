const express = require("express");

const app = express();
const notes = [{ id: 1, text: "water the plants" }];

app.get("/healthz", (_request, response) => {
  response.send("ok");
});

app.get("/api/notes", (_request, response) => {
  response.json(notes);
});

app.use(express.static("public"));

const port = Number(process.env.PORT || "3000");
app.listen(port, "127.0.0.1", () => {
  console.log(`listening on ${port}`);
});
