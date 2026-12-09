/**
 * One exact public-domain King James verse for each calendar day,
 * plus the vacation instant: 17 December 2026, 4:30 p.m. America/Toronto.
 *
 * December has its own verse for every date, in nativity order, so the
 * countdown month reads as one story. Any other date uses that same set,
 * picked from the day of the year, so each calendar day still has one verse.
 * The wording is the public-domain KJV, including its punctuation.
 */

export const TIME_ZONE = "America/Toronto";

export const VACATION = {
  year: 2026,
  month: 12,
  day: 17,
  hour: 16,
  minute: 30,
};

/** @type {Record<number, {reference: string, text: string}>} */
export const DECEMBER = {
  1: { reference: "Isaiah 9:2", text: "The people that walked in darkness have seen a great light: they that dwell in the land of the shadow of death, upon them hath the light shined." },
  2: { reference: "Isaiah 7:14", text: "Therefore the Lord himself shall give you a sign; Behold, a virgin shall conceive, and bear a son, and shall call his name Immanuel." },
  3: { reference: "Isaiah 9:6", text: "For unto us a child is born, unto us a son is given: and the government shall be upon his shoulder: and his name shall be called Wonderful, Counsellor, The mighty God, The everlasting Father, The Prince of Peace." },
  4: { reference: "Micah 5:2", text: "But thou, Bethlehem Ephratah, though thou be little among the thousands of Judah, yet out of thee shall he come forth unto me that is to be ruler in Israel; whose goings forth have been from of old, from everlasting." },
  5: { reference: "Matthew 1:18", text: "Now the birth of Jesus Christ was on this wise: When as his mother Mary was espoused to Joseph, before they came together, she was found with child of the Holy Ghost." },
  6: { reference: "Matthew 1:21", text: "And she shall bring forth a son, and thou shalt call his name JESUS: for he shall save his people from their sins." },
  7: { reference: "Matthew 1:23", text: "Behold, a virgin shall be with child, and shall bring forth a son, and they shall call his name Emmanuel, which being interpreted is, God with us." },
  8: { reference: "Luke 1:31", text: "And, behold, thou shalt conceive in thy womb, and bring forth a son, and shalt call his name JESUS." },
  9: { reference: "Luke 1:32", text: "He shall be great, and shall be called the Son of the Highest: and the Lord God shall give unto him the throne of his father David:" },
  10: { reference: "Luke 1:35", text: "And the angel answered and said unto her, The Holy Ghost shall come upon thee, and the power of the Highest shall overshadow thee: therefore also that holy thing which shall be born of thee shall be called the Son of God." },
  11: { reference: "Luke 2:1", text: "And it came to pass in those days, that there went out a decree from Caesar Augustus, that all the world should be taxed." },
  12: { reference: "Luke 2:4", text: "And Joseph also went up from Galilee, out of the city of Nazareth, into Judaea, unto the city of David, which is called Bethlehem; (because he was of the house and lineage of David:)" },
  13: { reference: "Luke 2:6", text: "And so it was, that, while they were there, the days were accomplished that she should be delivered." },
  14: { reference: "Luke 2:7", text: "And she brought forth her firstborn son, and wrapped him in swaddling clothes, and laid him in a manger; because there was no room for them in the inn." },
  15: { reference: "Luke 2:8", text: "And there were in the same country shepherds abiding in the field, keeping watch over their flock by night." },
  16: { reference: "Luke 2:9", text: "And, lo, the angel of the Lord came upon them, and the glory of the Lord shone round about them: and they were sore afraid." },
  17: { reference: "Luke 2:10", text: "And the angel said unto them, Fear not: for, behold, I bring you good tidings of great joy, which shall be to all people." },
  18: { reference: "Luke 2:12", text: "And this shall be a sign unto you; Ye shall find the babe wrapped in swaddling clothes, lying in a manger." },
  19: { reference: "Luke 2:13", text: "And suddenly there was with the angel a multitude of the heavenly host praising God, and saying," },
  20: { reference: "Luke 2:14", text: "Glory to God in the highest, and on earth peace, good will toward men." },
  21: { reference: "Luke 2:15", text: "And it came to pass, as the angels were gone away from them into heaven, the shepherds said one to another, Let us now go even unto Bethlehem, and see this thing which is come to pass, which the Lord hath made known unto us." },
  22: { reference: "Luke 2:16", text: "And they came with haste, and found Mary, and Joseph, and the babe lying in a manger." },
  23: { reference: "Matthew 2:1", text: "Now when Jesus was born in Bethlehem of Judaea in the days of Herod the king, behold, there came wise men from the east to Jerusalem," },
  24: { reference: "Matthew 2:2", text: "Saying, Where is he that is born King of the Jews? for we have seen his star in the east, and are come to worship him." },
  25: { reference: "Luke 2:11", text: "For unto you is born this day in the city of David a Saviour, which is Christ the Lord." },
  26: { reference: "Matthew 2:10", text: "When they saw the star, they rejoiced with exceeding great joy." },
  27: { reference: "Matthew 2:11", text: "And when they were come into the house, they saw the young child with Mary his mother, and fell down, and worshipped him: and when they had opened their treasures, they presented unto him gifts; gold, and frankincense, and myrrh." },
  28: { reference: "Luke 2:20", text: "And the shepherds returned, glorifying and praising God for all the things that they had heard and seen, as it was told unto them." },
  29: { reference: "John 1:14", text: "And the Word was made flesh, and dwelt among us, (and we beheld his glory, the glory as of the only begotten of the Father,) full of grace and truth." },
  30: { reference: "Luke 2:19", text: "But Mary kept all these things, and pondered them in her heart." },
  31: { reference: "Luke 2:17", text: "And when they had seen it, they made known abroad the saying which was told them concerning this child." },
};

const FALLBACK = Object.keys(DECEMBER)
  .map(Number)
  .sort((a, b) => a - b)
  .map((day) => DECEMBER[day]);

function zonedParts(date, timeZone) {
  const fmt = new Intl.DateTimeFormat("en-US", {
    timeZone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    second: "2-digit",
    hourCycle: "h23",
  });
  const map = {};
  for (const part of fmt.formatToParts(date)) {
    if (part.type !== "literal") map[part.type] = part.value;
  }
  let hour = Number(map.hour);
  if (hour === 24) hour = 0;
  return {
    year: Number(map.year),
    month: Number(map.month),
    day: Number(map.day),
    hour,
    minute: Number(map.minute),
    second: Number(map.second),
  };
}

function timeZoneOffsetMs(date, timeZone) {
  const parts = zonedParts(date, timeZone);
  const asUtc = Date.UTC(
    parts.year,
    parts.month - 1,
    parts.day,
    parts.hour,
    parts.minute,
    parts.second
  );
  return asUtc - Math.floor(date.getTime() / 1000) * 1000;
}

export function zonedLocalToUtc(year, month, day, hour, minute, timeZone) {
  let utc = Date.UTC(year, month - 1, day, hour, minute, 0);
  for (let i = 0; i < 3; i += 1) {
    const offset = timeZoneOffsetMs(new Date(utc), timeZone);
    const next = Date.UTC(year, month - 1, day, hour, minute, 0) - offset;
    if (next === utc) break;
    utc = next;
  }
  return new Date(utc);
}

export function vacationInstant(timeZone = TIME_ZONE) {
  return zonedLocalToUtc(
    VACATION.year,
    VACATION.month,
    VACATION.day,
    VACATION.hour,
    VACATION.minute,
    timeZone
  );
}

export function isOff(date, timeZone = TIME_ZONE) {
  return date.getTime() >= vacationInstant(timeZone).getTime();
}

function dayOfYear(year, month, day) {
  const current = Date.UTC(year, month - 1, day);
  const start = Date.UTC(year, 0, 1);
  return Math.round((current - start) / 86400000);
}

export function verseFor(date, timeZone = TIME_ZONE) {
  const parts = zonedParts(date, timeZone);
  if (parts.month === 12) return DECEMBER[parts.day];
  const index = dayOfYear(parts.year, parts.month, parts.day) % FALLBACK.length;
  return FALLBACK[index];
}

export function remainingParts(ms) {
  const total = Math.max(0, Math.floor(ms / 1000));
  return {
    days: Math.floor(total / 86400),
    hours: Math.floor((total % 86400) / 3600),
    minutes: Math.floor((total % 3600) / 60),
    seconds: total % 60,
  };
}

