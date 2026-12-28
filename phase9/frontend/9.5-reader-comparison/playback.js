function updatePlaybacks(t) {
  if (page === 'race') {
    if (running) paintRace(progress || 0);
    else if (raceStart !== null) {
      const fraction = clamp((t - raceStart) / (reduced ? 400 : 3400), 0, 1);
      paintRace(fraction);
      if (fraction === 1) {
        raceStart = null;
        prepareRace();
      }
    }
  }
}
