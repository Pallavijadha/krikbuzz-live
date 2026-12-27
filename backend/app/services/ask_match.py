
# import logging
# import re
# from collections import defaultdict

# from groq import Groq
# from sqlalchemy.orm import Session

# from app.core.config import settings
# from app.models.ball import Ball
# from app.models.innings import Innings
# from app.models.match import Match

# logger = logging.getLogger(__name__)

# MODEL_NAME = "openai/gpt-oss-20b"


# # ---------------------------------------------------------
# # GENERAL HELPERS
# # ---------------------------------------------------------

# def normalize_question(question: str) -> str:
#     question = (question or "").lower().strip()
#     question = re.sub(r"[^a-z0-9\s-]", " ", question)
#     question = re.sub(r"\s+", " ", question)
#     return question


# def format_overs(legal_balls: int) -> str:
#     legal_balls = int(legal_balls or 0)
#     return f"{legal_balls // 6}.{legal_balls % 6}"


# def get_match_and_innings(db: Session, match_id: str):
#     match = db.query(Match).filter(Match.id == match_id).first()

#     if not match:
#         return None, None

#     innings = None

#     if match.current_innings_id:
#         innings = (
#             db.query(Innings)
#             .filter(Innings.id == match.current_innings_id)
#             .first()
#         )

#     if not innings:
#         innings = (
#             db.query(Innings)
#             .filter(Innings.match_id == match_id)
#             .order_by(Innings.innings_number.desc())
#             .first()
#         )

#     return match, innings


# def get_innings_balls(db: Session, innings_id):
#     if innings_id is None:
#         return []

#     return (
#         db.query(Ball)
#         .filter(Ball.innings_id == innings_id)
#         .order_by(Ball.seq.asc())
#         .all()
#     )


# # ---------------------------------------------------------
# # BALL AND SCORECARD STATISTICS
# # ---------------------------------------------------------

# def get_batting_statistics(balls):
#     statistics = defaultdict(lambda: {
#         "runs": 0,
#         "balls": 0,
#         "fours": 0,
#         "sixes": 0,
#         "dismissed": False,
#     })

#     for ball in balls:
#         batter = ball.striker

#         if not batter:
#             continue

#         batter_runs = int(ball.batter_runs or 0)

#         statistics[batter]["runs"] += batter_runs

#         if ball.is_legal:
#             statistics[batter]["balls"] += 1

#         if batter_runs == 4:
#             statistics[batter]["fours"] += 1

#         elif batter_runs == 6:
#             statistics[batter]["sixes"] += 1

#         if ball.is_wicket and ball.dismissed_player:
#             statistics[ball.dismissed_player]["dismissed"] = True

#     result = []

#     for player, data in statistics.items():
#         runs = data["runs"]
#         faced = data["balls"]

#         result.append({
#             "player": player,
#             "runs": runs,
#             "balls": faced,
#             "fours": data["fours"],
#             "sixes": data["sixes"],
#             "strike_rate": round(runs * 100 / faced, 2) if faced else 0,
#             "dismissed": data["dismissed"],
#         })

#     return sorted(result, key=lambda item: item["runs"], reverse=True)


# def get_bowling_statistics(balls):
#     statistics = defaultdict(lambda: {
#         "runs_conceded": 0,
#         "legal_balls": 0,
#         "wickets": 0,
#     })

#     for ball in balls:
#         bowler = ball.bowler

#         if not bowler:
#             continue

#         statistics[bowler]["runs_conceded"] += int(ball.total_runs or 0)

#         if ball.is_legal:
#             statistics[bowler]["legal_balls"] += 1

#         if ball.is_wicket:
#             statistics[bowler]["wickets"] += 1

#     result = []

#     for player, data in statistics.items():
#         legal_balls = data["legal_balls"]
#         runs = data["runs_conceded"]

#         result.append({
#             "player": player,
#             "runs_conceded": runs,
#             "legal_balls": legal_balls,
#             "overs": format_overs(legal_balls),
#             "wickets": data["wickets"],
#             "economy": round(
#                 runs * 6 / legal_balls, 2
#             ) if legal_balls else 0,
#         })

#     return sorted(
#         result,
#         key=lambda item: (item["wickets"], -item["economy"]),
#         reverse=True,
#     )


# def get_wicket_details(balls):
#     result = []

#     for ball in balls:
#         if ball.is_wicket:
#             result.append({
#                 "over": ball.over_number,
#                 "ball": ball.ball_number,
#                 "dismissed_player": ball.dismissed_player,
#                 "bowler": ball.bowler,
#                 "wicket_type": ball.wicket_type,
#             })

#     return result


# def get_recent_deliveries(balls, count=6):
#     result = []

#     for ball in balls[-count:]:
#         result.append({
#             "seq": ball.seq,
#             "over": ball.over_number,
#             "ball": ball.ball_number,
#             "striker": ball.striker,
#             "non_striker": ball.non_striker,
#             "bowler": ball.bowler,
#             "batter_runs": int(ball.batter_runs or 0),
#             "extra_runs": int(ball.extra_runs or 0),
#             "total_runs": int(ball.total_runs or 0),
#             "extra_type": ball.extra_type,
#             "is_legal": bool(ball.is_legal),
#             "is_wicket": bool(ball.is_wicket),
#             "wicket_type": ball.wicket_type,
#             "dismissed_player": ball.dismissed_player,
#         })

#     return result


# # ---------------------------------------------------------
# # COMPLETE MATCH CONTEXT
# # ---------------------------------------------------------

# def build_question_context(db: Session, match_id: str, question=None):
#     match, innings = get_match_and_innings(db, match_id)

#     if not match:
#         return None

#     balls = get_innings_balls(db, innings.id) if innings else []

#     if innings:
#         runs = int(innings.total_runs or 0)
#         wickets = int(innings.total_wickets or 0)
#         legal_balls = int(innings.legal_balls or 0)

#         batting_team = innings.batting_team
#         bowling_team = innings.bowling_team
#         innings_number = innings.innings_number
#         innings_status = innings.status
#     else:
#         runs = int(match.total_runs or 0)
#         wickets = int(match.total_wickets or 0)
#         legal_balls = int(match.legal_balls or 0)

#         batting_team = None
#         bowling_team = None
#         innings_number = None
#         innings_status = None

#     # Fall back to delivery records if innings totals are zero.
#     if innings and balls:
#         if runs == 0:
#             runs = sum(int(ball.total_runs or 0) for ball in balls)

#         if wickets == 0:
#             wickets = sum(1 for ball in balls if ball.is_wicket)

#         if legal_balls == 0:
#             legal_balls = sum(1 for ball in balls if ball.is_legal)

#     run_rate = (
#         round(runs * 6 / legal_balls, 2)
#         if legal_balls else 0
#     )

#     previous_innings = []

#     if innings:
#         previous_innings = (
#             db.query(Innings)
#             .filter(
#                 Innings.match_id == match_id,
#                 Innings.innings_number < innings.innings_number,
#             )
#             .order_by(Innings.innings_number.asc())
#             .all()
#         )

#     target = None

#     if previous_innings:
#         previous_total = sum(
#             int(item.total_runs or 0)
#             for item in previous_innings
#         )
#         target = previous_total + 1

#     runs_needed = max(target - runs, 0) if target else None

#     # Standard limited-overs calculation.
#     # The actual match format is not stored in the supplied schema.
#     balls_remaining = max(120 - legal_balls, 0) if target else None

#     batting_statistics = get_batting_statistics(balls)
#     bowling_statistics = get_bowling_statistics(balls)
#     wicket_details = get_wicket_details(balls)

#     latest_ball = balls[-1] if balls else None

#     latest_over = (
#         latest_ball.over_number
#         if latest_ball else None
#     )

#     last_over_balls = [
#         ball for ball in balls
#         if latest_over is not None
#         and ball.over_number == latest_over
#     ]

#     return {
#         "match": {
#             "id": match.id,
#             "team_a": match.team_a,
#             "team_b": match.team_b,
#             "team_a_short": match.team_a_short,
#             "team_b_short": match.team_b_short,
#             "venue": match.venue,
#             "status": match.status,
#         },
#         "innings": {
#             "number": innings_number,
#             "status": innings_status,
#             "batting_team": batting_team,
#             "bowling_team": bowling_team,
#             "runs": runs,
#             "wickets": wickets,
#             "legal_balls": legal_balls,
#             "overs": format_overs(legal_balls),
#             "run_rate": run_rate,
#         },
#         "target": target,
#         "runs_needed": runs_needed,
#         "balls_remaining": balls_remaining,
#         "current_striker": latest_ball.striker if latest_ball else None,
#         "current_non_striker": latest_ball.non_striker if latest_ball else None,
#         "current_bowler": latest_ball.bowler if latest_ball else None,
#         "last_ball": get_recent_deliveries(balls, 1),
#         "recent_deliveries": get_recent_deliveries(balls, 6),
#         "last_over_deliveries": [
#             {
#                 "over": ball.over_number,
#                 "ball": ball.ball_number,
#                 "runs": int(ball.total_runs or 0),
#                 "is_wicket": bool(ball.is_wicket),
#                 "dismissed_player": ball.dismissed_player,
#                 "extra_type": ball.extra_type,
#             }
#             for ball in last_over_balls
#         ],
#         "batting_statistics": batting_statistics,
#         "bowling_statistics": bowling_statistics,
#         "wicket_details": wicket_details,
#         "fours": sum(
#             1 for ball in balls if int(ball.batter_runs or 0) == 4
#         ),
#         "sixes": sum(
#             1 for ball in balls if int(ball.batter_runs or 0) == 6
#         ),
#     }


# # ---------------------------------------------------------
# # QUESTION CLASSIFICATION
# # ---------------------------------------------------------

# def identify_question_type(question: str):
#     text = normalize_question(question)

#     # Teams and match details
#     if any(x in text for x in (
#         "which teams are playing",
#         "which team is playing",
#         "who is playing",
#         "teams playing",
#         "playing teams",
#         "team a and team b",
#     )):
#         return "teams"

#     if any(x in text for x in (
#         "venue",
#         "stadium",
#         "ground",
#         "where is the match",
#         "where is it being played",
#         "match location",
#     )):
#         return "venue"

#     if any(x in text for x in (
#         "match status",
#         "is the match live",
#         "is it live",
#         "match state",
#         "is match completed",
#     )):
#         return "status"

#     # Current batting and bowling teams
#     if any(x in text for x in (
#         "current batting team",
#         "which team is batting",
#         "which team is currently batting",
#         "which side is currently batting",
#         "who is batting",
#         "who is currently batting",
#         "currently batting",
#         "batting team",
#         "batting side",
#         "team batting",
#     )):
#         return "batting_team"

#     if any(x in text for x in (
#         "current bowling team",
#         "which team is bowling",
#         "which team is currently bowling",
#         "which side is bowling",
#         "who is bowling",
#         "bowling team",
#         "bowling side",
#         "team bowling",
#     )):
#         return "bowling_team"

#     # Current players
#     if any(x in text for x in (
#         "non striker",
#         "non-striker",
#         "who is not on strike",
#         "other batter",
#         "other batsman",
#     )):
#         return "non_striker"

#     if any(x in text for x in (
#         "current striker",
#         "who is on strike",
#         "who is facing",
#         "who is facing the ball",
#         "batter on strike",
#         "batsman on strike",
#         "striker",
#     )):
#         return "striker"

#     if any(x in text for x in (
#         "current bowler",
#         "who is the bowler",
#         "who is bowling now",
#         "who is bowling currently",
#         "bowler now",
#         "which bowler is bowling",
#     )):
#         return "current_bowler"

#     # Recent deliveries
#     if any(x in text for x in (
#         "last ball",
#         "previous ball",
#         "last delivery",
#         "previous delivery",
#         "what happened in the last ball",
#     )):
#         return "last_ball"

#     if any(x in text for x in (
#         "last over",
#         "previous over",
#         "latest over",
#         "what happened in the over",
#     )):
#         return "last_over"

#     if any(x in text for x in (
#         "last six balls",
#         "last 6 balls",
#         "recent balls",
#         "recent deliveries",
#         "recent overs",
#         "what happened recently",
#     )):
#         return "recent"

#     # Batting statistics
#     if any(x in text for x in (
#         "top scorer",
#         "highest scorer",
#         "most runs",
#         "who scored the most",
#         "best batsman",
#         "best batter",
#         "leading run scorer",
#     )):
#         return "top_scorer"

#     if any(x in text for x in (
#         "batting statistics",
#         "batting stats",
#         "all batsmen",
#         "all batters",
#         "batter scorecard",
#         "batting scorecard",
#         "player runs",
#     )):
#         return "batting_stats"

#     # Bowling statistics
#     if any(x in text for x in (
#         "top bowler",
#         "best bowler",
#         "most wickets",
#         "highest wickets",
#         "leading wicket taker",
#         "wickets taken by",
#     )):
#         return "top_bowler"

#     if any(x in text for x in (
#         "bowling statistics",
#         "bowling stats",
#         "bowling figures",
#         "bowling scorecard",
#         "all bowlers",
#     )):
#         return "bowling_stats"

#     # Boundaries
#     if any(x in text for x in (
#         "how many fours",
#         "number of fours",
#         "total fours",
#         "four count",
#         "fours hit",
#     )):
#         return "fours"

#     if any(x in text for x in (
#         "how many sixes",
#         "number of sixes",
#         "total sixes",
#         "six count",
#         "sixes hit",
#     )):
#         return "sixes"

#     # Wickets
#     if any(x in text for x in (
#         "who got out",
#         "who was dismissed",
#         "dismissed players",
#         "fall of wickets",
#         "wicket details",
#         "wicket history",
#     )):
#         return "wicket_details"

#     if any(x in text for x in (
#         "how many wickets",
#         "wickets fallen",
#         "wickets lost",
#         "total wickets",
#         "wickets down",
#     )):
#         return "wickets"

#     # Score and innings
#     if any(x in text for x in (
#         "run rate",
#         "current run rate",
#         "scoring rate",
#         "runrate",
#     )):
#         return "run_rate"

#     if any(x in text for x in (
#         "how many overs",
#         "overs completed",
#         "current over",
#         "overs bowled",
#         "balls bowled",
#         "how many balls",
#     )):
#         return "overs"

#     if any(x in text for x in (
#         "runs needed",
#         "runs required",
#         "how many runs to win",
#         "target",
#         "required run rate",
#         "can they win",
#         "match situation",
#     )):
#         return "match_situation"

#     if any(x in text for x in (
#         "current score",
#         "what is the score",
#         "what is the current score",
#         "score now",
#         "team score",
#         "total score",
#         "how many runs",
#         "scorecard",
#     )):
#         return "score"

#     # Summary
#     if any(x in text for x in (
#         "match summary",
#         "summarize the match",
#         "summary of the match",
#         "tell me about the match",
#         "match overview",
#         "give me an overview",
#     )):
#         return "summary"

#     return "general"


# # ---------------------------------------------------------
# # DIRECT ANSWERS FROM DATABASE
# # ---------------------------------------------------------

# def format_batting_statistics(statistics):
#     if not statistics:
#         return "No batting records are available yet."

#     lines = []

#     for item in statistics:
#         lines.append(
#             f"{item['player']}: {item['runs']} runs off "
#             f"{item['balls']} balls, {item['fours']} fours, "
#             f"{item['sixes']} sixes, strike rate "
#             f"{item['strike_rate']}."
#         )

#     return "\n".join(lines)


# def format_bowling_statistics(statistics):
#     if not statistics:
#         return "No bowling records are available yet."

#     lines = []

#     for item in statistics:
#         lines.append(
#             f"{item['player']}: {item['wickets']} wickets, "
#             f"{item['runs_conceded']} recorded runs conceded, "
#             f"{item['overs']} overs, economy {item['economy']}."
#         )

#     return "\n".join(lines)


# def answer_from_match_data(question: str, context: dict):
#     question_type = identify_question_type(question)

#     match = context["match"]
#     innings = context["innings"]

#     if question_type == "teams":
#         return f"{match['team_a']} are playing {match['team_b']}."

#     if question_type == "venue":
#         return (
#             f"The match is being played at {match['venue']}."
#             if match["venue"]
#             else "The match venue is not available in the records."
#         )

#     if question_type == "status":
#         return f"The recorded match status is {match['status']}."

#     if question_type == "batting_team":
#         return (
#             f"{innings['batting_team']} are currently batting."
#             if innings["batting_team"]
#             else "The current batting team is not available in the records."
#         )

#     if question_type == "bowling_team":
#         return (
#             f"{innings['bowling_team']} are currently bowling."
#             if innings["bowling_team"]
#             else "The current bowling team is not available in the records."
#         )

#     if question_type == "striker":
#         return (
#             f"{context['current_striker']} is currently on strike."
#             if context["current_striker"]
#             else "The current striker is not available in the ball records."
#         )

#     if question_type == "non_striker":
#         return (
#             f"{context['current_non_striker']} is the current non-striker."
#             if context["current_non_striker"]
#             else "The non-striker is not available in the ball records."
#         )

#     if question_type == "current_bowler":
#         return (
#             f"{context['current_bowler']} is the latest recorded bowler."
#             if context["current_bowler"]
#             else "The current bowler is not available in the ball records."
#         )

#     if question_type == "score":
#         return (
#             f"{innings['batting_team'] or 'The batting team'} "
#             f"are on {innings['runs']}/{innings['wickets']} "
#             f"after {innings['overs']} overs."
#         )

#     if question_type == "wickets":
#         return f"{innings['wickets']} wickets have fallen."

#     if question_type == "run_rate":
#         return f"The current run rate is {innings['run_rate']} runs per over."

#     if question_type == "overs":
#         return (
#             f"{innings['overs']} overs have been completed "
#             f"({innings['legal_balls']} legal balls)."
#         )

#     if question_type == "top_scorer":
#         stats = context["batting_statistics"]

#         if not stats:
#             return "No batting records are available yet."

#         top = max(stats, key=lambda item: item["runs"])

#         return (
#             f"{top['player']} is the top scorer with "
#             f"{top['runs']} runs from {top['balls']} balls."
#         )

#     if question_type == "batting_stats":
#         return format_batting_statistics(context["batting_statistics"])

#     if question_type == "top_bowler":
#         stats = context["bowling_statistics"]

#         if not stats:
#             return "No bowling records are available yet."

#         top = max(stats, key=lambda item: item["wickets"])

#         return (
#             f"{top['player']} has taken {top['wickets']} wickets "
#             f"and conceded {top['runs_conceded']} recorded runs."
#         )

#     if question_type == "bowling_stats":
#         return (
#             format_bowling_statistics(context["bowling_statistics"])
#             + "\nNote: runs conceded are calculated from recorded total "
#               "delivery runs. Extra-type deductions are not available "
#               "in the current calculation."
#         )

#     if question_type == "fours":
#         return f"{context['fours']} fours have been recorded."

#     if question_type == "sixes":
#         return f"{context['sixes']} sixes have been recorded."

#     if question_type == "wicket_details":
#         wickets = context["wicket_details"]

#         if not wickets:
#             return "No wickets have been recorded in this innings."

#         lines = []

#         for wicket in wickets:
#             lines.append(
#                 f"{wicket['dismissed_player'] or 'Unknown batter'} "
#                 f"was dismissed at {wicket['over']}.{wicket['ball']}. "
#                 f"Bowler: {wicket['bowler'] or 'Unknown'}. "
#                 f"Dismissal: {wicket['wicket_type'] or 'Not recorded'}."
#             )

#         return "\n".join(lines)

#     if question_type == "last_ball":
#         deliveries = context["last_ball"]

#         if not deliveries:
#             return "No delivery has been recorded yet."

#         ball = deliveries[-1]

#         result = (
#             f"Latest recorded delivery: {ball['over']}.{ball['ball']}. "
#             f"{ball['striker']} faced {ball['bowler']}. "
#             f"Runs scored: {ball['total_runs']}."
#         )

#         if ball["is_wicket"]:
#             result += (
#                 f" Wicket: {ball['dismissed_player'] or 'Batter dismissed'}."
#             )

#         if ball["extra_type"]:
#             result += f" Extra: {ball['extra_type']}."

#         return result

#     if question_type == "recent":
#         deliveries = context["recent_deliveries"]

#         if not deliveries:
#             return "No recent deliveries are available."

#         lines = []

#         for ball in deliveries:
#             result = (
#                 f"{ball['over']}.{ball['ball']}: "
#                 f"{ball['total_runs']} runs"
#             )

#             if ball["is_wicket"]:
#                 result += (
#                     f", wicket of "
#                     f"{ball['dismissed_player'] or 'unknown batter'}"
#                 )

#             if ball["extra_type"]:
#                 result += f", {ball['extra_type']}"

#             lines.append(result)

#         return "Recent recorded deliveries:\n" + "\n".join(lines)

#     if question_type == "last_over":
#         deliveries = context["last_over_deliveries"]

#         if not deliveries:
#             return "No over records are available yet."

#         total_runs = sum(item["runs"] for item in deliveries)
#         total_wickets = sum(
#             1 for item in deliveries if item["is_wicket"]
#         )

#         over_number = deliveries[-1]["over"]

#         return (
#             f"Latest recorded over number {over_number}: "
#             f"{total_runs} runs and {total_wickets} wickets "
#             f"from {len(deliveries)} recorded deliveries."
#         )

#     if question_type == "match_situation":
#         if context["target"] is None:
#             return (
#                 f"{innings['batting_team'] or 'The batting team'} "
#                 f"are on {innings['runs']}/{innings['wickets']} "
#                 f"after {innings['overs']} overs. "
#                 "A target is not available from the recorded innings."
#             )

#         return (
#             f"{innings['batting_team']} need "
#             f"{context['runs_needed']} more runs to reach "
#             f"the target of {context['target']}. "
#             f"{context['balls_remaining']} balls remain, assuming "
#             f"a standard 20-over innings."
#         )

#     if question_type == "summary":
#         return (
#             f"{match['team_a']} vs {match['team_b']} at "
#             f"{match['venue'] or 'an unrecorded venue'}. "
#             f"Status: {match['status']}. "
#             f"Current innings: {innings['batting_team'] or 'Unknown'} "
#             f"{innings['runs']}/{innings['wickets']} "
#             f"({innings['overs']} overs). "
#             f"Run rate: {innings['run_rate']}."
#         )

#     return None


# # ---------------------------------------------------------
# # AI FALLBACK FOR GENERAL MATCH QUESTIONS
# # ---------------------------------------------------------

# def ask_match_question(db: Session, match_id: str, question: str):
#     question = (question or "").strip()

#     if not question:
#         return "Please enter a match-related question."

#     try:
#         context = build_question_context(db, match_id, question)

#         if not context:
#             return "I could not find the requested match."

#         # First answer directly from database.
#         direct_answer = answer_from_match_data(question, context)

#         if direct_answer:
#             return direct_answer

#         # Only use Groq for questions requiring AI interpretation.
#         if not settings.GROQ_API_KEY:
#             return (
#                 "I can answer recorded match and scorecard questions, "
#                 "but AI access is not currently configured."
#             )

#         client = Groq(api_key=settings.GROQ_API_KEY)

#         response = client.chat.completions.create(
#             model=MODEL_NAME,
#             temperature=0.1,
#             messages=[
#                 {
#                     "role": "system",
#                     "content": (
#                         "You are Krikbuzz Live, a cricket match assistant. "
#                         "Answer questions about the supplied match only. "
#                         "Use only the provided recorded match data. "
#                         "Never invent scores, players, events, statistics, "
#                         "targets, or match facts. If the answer is missing "
#                         "from the data, clearly say so. If the question is "
#                         "unrelated to the match, politely explain that you "
#                         "answer questions about this match. Keep answers "
#                         "clear and concise."
#                     ),
#                 },
#                 {
#                     "role": "user",
#                     "content": (
#                         f"Question: {question}\n\n"
#                         f"Recorded match data:\n{context}"
#                     ),
#                 },
#             ],
#         )

#         answer = response.choices[0].message.content

#         return answer.strip() if answer else (
#             "I could not generate an answer from the available match data."
#         )

#     except Exception:
#         logger.exception("Ask Match failed for match %s", match_id)
#         return "Sorry,I cannot answer that question at the moment. Please try again later."




# import logging
# import re
# from collections import defaultdict

# from sqlalchemy.orm import Session

# from app.core.config import settings
# from app.models.ball import Ball
# from app.models.innings import Innings
# from app.models.match import Match

# logger = logging.getLogger(__name__)

# MODEL_NAME = "openai/gpt-oss-20b"


# # ---------------------------------------------------------
# # GENERAL HELPERS
# # ---------------------------------------------------------

# def normalize_question(question: str) -> str:
#     question = (question or "").lower().strip()
#     question = re.sub(r"[^a-z0-9\s-]", " ", question)
#     question = re.sub(r"\s+", " ", question)
#     return question


# def format_overs(legal_balls: int) -> str:
#     legal_balls = int(legal_balls or 0)
#     return f"{legal_balls // 6}.{legal_balls % 6}"


# def get_match_and_innings(db: Session, match_id: str):
#     match = db.query(Match).filter(Match.id == match_id).first()

#     if not match:
#         return None, None

#     innings = None

#     if match.current_innings_id:
#         innings = (
#             db.query(Innings)
#             .filter(Innings.id == match.current_innings_id)
#             .first()
#         )

#     if not innings:
#         innings = (
#             db.query(Innings)
#             .filter(Innings.match_id == match_id)
#             .order_by(Innings.innings_number.desc())
#             .first()
#         )

#     return match, innings


# def get_innings_balls(db: Session, innings_id):
#     if innings_id is None:
#         return []

#     return (
#         db.query(Ball)
#         .filter(Ball.innings_id == innings_id)
#         .order_by(Ball.seq.asc())
#         .all()
#     )


# # ---------------------------------------------------------
# # BALL AND SCORECARD STATISTICS
# # ---------------------------------------------------------

# def get_batting_statistics(balls):
#     statistics = defaultdict(lambda: {
#         "runs": 0,
#         "balls": 0,
#         "fours": 0,
#         "sixes": 0,
#         "dismissed": False,
#     })

#     for ball in balls:
#         batter = ball.striker

#         if not batter:
#             continue

#         batter_runs = int(ball.batter_runs or 0)

#         statistics[batter]["runs"] += batter_runs

#         if ball.is_legal:
#             statistics[batter]["balls"] += 1

#         if batter_runs == 4:
#             statistics[batter]["fours"] += 1

#         elif batter_runs == 6:
#             statistics[batter]["sixes"] += 1

#         if ball.is_wicket and ball.dismissed_player:
#             statistics[ball.dismissed_player]["dismissed"] = True

#     result = []

#     for player, data in statistics.items():
#         runs = data["runs"]
#         faced = data["balls"]

#         result.append({
#             "player": player,
#             "runs": runs,
#             "balls": faced,
#             "fours": data["fours"],
#             "sixes": data["sixes"],
#             "strike_rate": round(runs * 100 / faced, 2) if faced else 0,
#             "dismissed": data["dismissed"],
#         })

#     return sorted(result, key=lambda item: item["runs"], reverse=True)


# def get_bowling_statistics(balls):
#     statistics = defaultdict(lambda: {
#         "runs_conceded": 0,
#         "legal_balls": 0,
#         "wickets": 0,
#     })

#     for ball in balls:
#         bowler = ball.bowler

#         if not bowler:
#             continue

#         statistics[bowler]["runs_conceded"] += int(ball.total_runs or 0)

#         if ball.is_legal:
#             statistics[bowler]["legal_balls"] += 1

#         if ball.is_wicket:
#             statistics[bowler]["wickets"] += 1

#     result = []

#     for player, data in statistics.items():
#         legal_balls = data["legal_balls"]
#         runs = data["runs_conceded"]

#         result.append({
#             "player": player,
#             "runs_conceded": runs,
#             "legal_balls": legal_balls,
#             "overs": format_overs(legal_balls),
#             "wickets": data["wickets"],
#             "economy": round(
#                 runs * 6 / legal_balls, 2
#             ) if legal_balls else 0,
#         })

#     return sorted(
#         result,
#         key=lambda item: (item["wickets"], -item["economy"]),
#         reverse=True,
#     )


# def get_wicket_details(balls):
#     result = []

#     for ball in balls:
#         if ball.is_wicket:
#             result.append({
#                 "over": ball.over_number,
#                 "ball": ball.ball_number,
#                 "dismissed_player": ball.dismissed_player,
#                 "bowler": ball.bowler,
#                 "wicket_type": ball.wicket_type,
#             })

#     return result


# def get_recent_deliveries(balls, count=6):
#     result = []

#     for ball in balls[-count:]:
#         result.append({
#             "seq": ball.seq,
#             "over": ball.over_number,
#             "ball": ball.ball_number,
#             "striker": ball.striker,
#             "non_striker": ball.non_striker,
#             "bowler": ball.bowler,
#             "batter_runs": int(ball.batter_runs or 0),
#             "extra_runs": int(ball.extra_runs or 0),
#             "total_runs": int(ball.total_runs or 0),
#             "extra_type": ball.extra_type,
#             "is_legal": bool(ball.is_legal),
#             "is_wicket": bool(ball.is_wicket),
#             "wicket_type": ball.wicket_type,
#             "dismissed_player": ball.dismissed_player,
#         })

#     return result


# # ---------------------------------------------------------
# # COMPLETE MATCH CONTEXT
# # ---------------------------------------------------------

# def build_question_context(db: Session, match_id: str, question=None):
#     match, innings = get_match_and_innings(db, match_id)

#     if not match:
#         return None

#     balls = get_innings_balls(db, innings.id) if innings else []

#     if innings:
#         runs = int(innings.total_runs or 0)
#         wickets = int(innings.total_wickets or 0)
#         legal_balls = int(innings.legal_balls or 0)

#         batting_team = innings.batting_team
#         bowling_team = innings.bowling_team
#         innings_number = innings.innings_number
#         innings_status = innings.status
#     else:
#         runs = int(match.total_runs or 0)
#         wickets = int(match.total_wickets or 0)
#         legal_balls = int(match.legal_balls or 0)

#         batting_team = None
#         bowling_team = None
#         innings_number = None
#         innings_status = None

#     # Fall back to delivery records if innings totals are zero.
#     if innings and balls:
#         if runs == 0:
#             runs = sum(int(ball.total_runs or 0) for ball in balls)

#         if wickets == 0:
#             wickets = sum(1 for ball in balls if ball.is_wicket)

#         if legal_balls == 0:
#             legal_balls = sum(1 for ball in balls if ball.is_legal)

#     run_rate = (
#         round(runs * 6 / legal_balls, 2)
#         if legal_balls else 0
#     )

#     previous_innings = []

#     if innings:
#         previous_innings = (
#             db.query(Innings)
#             .filter(
#                 Innings.match_id == match_id,
#                 Innings.innings_number < innings.innings_number,
#             )
#             .order_by(Innings.innings_number.asc())
#             .all()
#         )

#     target = None

#     if previous_innings:
#         previous_total = sum(
#             int(item.total_runs or 0)
#             for item in previous_innings
#         )
#         target = previous_total + 1

#     runs_needed = max(target - runs, 0) if target else None

#     # Standard limited-overs calculation.
#     # The actual match format is not stored in the supplied schema.
#     balls_remaining = max(120 - legal_balls, 0) if target else None

#     batting_statistics = get_batting_statistics(balls)
#     bowling_statistics = get_bowling_statistics(balls)
#     wicket_details = get_wicket_details(balls)

#     latest_ball = balls[-1] if balls else None

#     latest_over = (
#         latest_ball.over_number
#         if latest_ball else None
#     )

#     last_over_balls = [
#         ball for ball in balls
#         if latest_over is not None
#         and ball.over_number == latest_over
#     ]

#     return {
#         "match": {
#             "id": match.id,
#             "team_a": match.team_a,
#             "team_b": match.team_b,
#             "team_a_short": match.team_a_short,
#             "team_b_short": match.team_b_short,
#             "venue": match.venue,
#             "status": match.status,
#         },
#         "innings": {
#             "number": innings_number,
#             "status": innings_status,
#             "batting_team": batting_team,
#             "bowling_team": bowling_team,
#             "runs": runs,
#             "wickets": wickets,
#             "legal_balls": legal_balls,
#             "overs": format_overs(legal_balls),
#             "run_rate": run_rate,
#         },
#         "target": target,
#         "runs_needed": runs_needed,
#         "balls_remaining": balls_remaining,
#         "current_striker": latest_ball.striker if latest_ball else None,
#         "current_non_striker": latest_ball.non_striker if latest_ball else None,
#         "current_bowler": latest_ball.bowler if latest_ball else None,
#         "last_ball": get_recent_deliveries(balls, 1),
#         "recent_deliveries": get_recent_deliveries(balls, 6),
#         "last_over_deliveries": [
#             {
#                 "over": ball.over_number,
#                 "ball": ball.ball_number,
#                 "runs": int(ball.total_runs or 0),
#                 "is_wicket": bool(ball.is_wicket),
#                 "dismissed_player": ball.dismissed_player,
#                 "extra_type": ball.extra_type,
#             }
#             for ball in last_over_balls
#         ],
#         "batting_statistics": batting_statistics,
#         "bowling_statistics": bowling_statistics,
#         "wicket_details": wicket_details,
#         "fours": sum(
#             1 for ball in balls if int(ball.batter_runs or 0) == 4
#         ),
#         "sixes": sum(
#             1 for ball in balls if int(ball.batter_runs or 0) == 6
#         ),
#     }


# # ---------------------------------------------------------
# # QUESTION CLASSIFICATION
# # ---------------------------------------------------------

# def identify_question_type(question: str):
#     text = normalize_question(question)

#     # Teams and match details
#     if any(x in text for x in (
#         "which teams are playing",
#         "which team is playing",
#         "who is playing",
#         "teams playing",
#         "playing teams",
#         "team a and team b",
#     )):
#         return "teams"

#     if any(x in text for x in (
#         "venue",
#         "stadium",
#         "ground",
#         "where is the match",
#         "where is it being played",
#         "match location",
#     )):
#         return "venue"

#     if any(x in text for x in (
#         "match status",
#         "is the match live",
#         "is it live",
#         "match state",
#         "is match completed",
#     )):
#         return "status"

#     # Current batting and bowling teams
#     if any(x in text for x in (
#         "current batting team",
#         "which team is batting",
#         "which team is currently batting",
#         "which side is currently batting",
#         "who is batting",
#         "who is currently batting",
#         "currently batting",
#         "batting team",
#         "batting side",
#         "team batting",
#     )):
#         return "batting_team"

#     if any(x in text for x in (
#         "current bowling team",
#         "which team is bowling",
#         "which team is currently bowling",
#         "which side is bowling",
#         "who is bowling",
#         "bowling team",
#         "bowling side",
#         "team bowling",
#     )):
#         return "bowling_team"

#     # Current players
#     if any(x in text for x in (
#         "non striker",
#         "non-striker",
#         "who is not on strike",
#         "other batter",
#         "other batsman",
#     )):
#         return "non_striker"

#     if any(x in text for x in (
#         "current striker",
#         "who is on strike",
#         "who is facing",
#         "who is facing the ball",
#         "batter on strike",
#         "batsman on strike",
#         "striker",
#     )):
#         return "striker"

#     if any(x in text for x in (
#         "current bowler",
#         "who is the bowler",
#         "who is bowling now",
#         "who is bowling currently",
#         "bowler now",
#         "which bowler is bowling",
#     )):
#         return "current_bowler"

#     # Recent deliveries
#     if any(x in text for x in (
#         "last ball",
#         "previous ball",
#         "last delivery",
#         "previous delivery",
#         "what happened in the last ball",
#     )):
#         return "last_ball"

#     if any(x in text for x in (
#         "last over",
#         "previous over",
#         "latest over",
#         "what happened in the over",
#     )):
#         return "last_over"

#     if any(x in text for x in (
#         "last six balls",
#         "last 6 balls",
#         "recent balls",
#         "recent deliveries",
#         "recent overs",
#         "what happened recently",
#     )):
#         return "recent"

#     # Batting statistics
#     if any(x in text for x in (
#         "top scorer",
#         "highest scorer",
#         "most runs",
#         "who scored the most",
#         "best batsman",
#         "best batter",
#         "leading run scorer",
#     )):
#         return "top_scorer"

#     if any(x in text for x in (
#         "batting statistics",
#         "batting stats",
#         "all batsmen",
#         "all batters",
#         "batter scorecard",
#         "batting scorecard",
#         "player runs",
#     )):
#         return "batting_stats"

#     # Bowling statistics
#     if any(x in text for x in (
#         "top bowler",
#         "best bowler",
#         "most wickets",
#         "highest wickets",
#         "leading wicket taker",
#         "wickets taken by",
#     )):
#         return "top_bowler"

#     if any(x in text for x in (
#         "bowling statistics",
#         "bowling stats",
#         "bowling figures",
#         "bowling scorecard",
#         "all bowlers",
#     )):
#         return "bowling_stats"

#     # Boundaries
#     if any(x in text for x in (
#         "how many fours",
#         "number of fours",
#         "total fours",
#         "four count",
#         "fours hit",
#     )):
#         return "fours"

#     if any(x in text for x in (
#         "how many sixes",
#         "number of sixes",
#         "total sixes",
#         "six count",
#         "sixes hit",
#     )):
#         return "sixes"

#     # Wickets
#     if any(x in text for x in (
#         "who got out",
#         "who was dismissed",
#         "dismissed players",
#         "fall of wickets",
#         "wicket details",
#         "wicket history",
#     )):
#         return "wicket_details"

#     if any(x in text for x in (
#         "how many wickets",
#         "wickets fallen",
#         "wickets lost",
#         "total wickets",
#         "wickets down",
#     )):
#         return "wickets"

#     # Score and innings
#     if any(x in text for x in (
#         "run rate",
#         "current run rate",
#         "scoring rate",
#         "runrate",
#     )):
#         return "run_rate"

#     if any(x in text for x in (
#         "how many overs",
#         "overs completed",
#         "current over",
#         "overs bowled",
#         "balls bowled",
#         "how many balls",
#     )):
#         return "overs"

#     if any(x in text for x in (
#         "runs needed",
#         "runs required",
#         "how many runs to win",
#         "target",
#         "required run rate",
#         "can they win",
#         "match situation",
#     )):
#         return "match_situation"

#     if any(x in text for x in (
#         "current score",
#         "what is the score",
#         "what is the current score",
#         "score now",
#         "team score",
#         "total score",
#         "how many runs",
#         "scorecard",
#     )):
#         return "score"

#     # Summary
#     if any(x in text for x in (
#         "match summary",
#         "summarize the match",
#         "summary of the match",
#         "tell me about the match",
#         "match overview",
#         "give me an overview",
#     )):
#         return "summary"

#     return "general"


# # ---------------------------------------------------------
# # DIRECT ANSWERS FROM DATABASE
# # ---------------------------------------------------------

# def format_batting_statistics(statistics):
#     if not statistics:
#         return "No batting records are available yet."

#     lines = []

#     for item in statistics:
#         lines.append(
#             f"{item['player']}: {item['runs']} runs off "
#             f"{item['balls']} balls, {item['fours']} fours, "
#             f"{item['sixes']} sixes, strike rate "
#             f"{item['strike_rate']}."
#         )

#     return "\n".join(lines)


# def format_bowling_statistics(statistics):
#     if not statistics:
#         return "No bowling records are available yet."

#     lines = []

#     for item in statistics:
#         lines.append(
#             f"{item['player']}: {item['wickets']} wickets, "
#             f"{item['runs_conceded']} recorded runs conceded, "
#             f"{item['overs']} overs, economy {item['economy']}."
#         )

#     return "\n".join(lines)


# def answer_from_match_data(question: str, context: dict):
#     question_type = identify_question_type(question)

#     match = context["match"]
#     innings = context["innings"]

#     if question_type == "teams":
#         return f"{match['team_a']} are playing {match['team_b']}."

#     if question_type == "venue":
#         return (
#             f"The match is being played at {match['venue']}."
#             if match["venue"]
#             else "The match venue is not available in the records."
#         )

#     if question_type == "status":
#         return f"The recorded match status is {match['status']}."

#     if question_type == "batting_team":
#         return (
#             f"{innings['batting_team']} are currently batting."
#             if innings["batting_team"]
#             else "The current batting team is not available in the records."
#         )

#     if question_type == "bowling_team":
#         return (
#             f"{innings['bowling_team']} are currently bowling."
#             if innings["bowling_team"]
#             else "The current bowling team is not available in the records."
#         )

#     if question_type == "striker":
#         return (
#             f"{context['current_striker']} is currently on strike."
#             if context["current_striker"]
#             else "The current striker is not available in the ball records."
#         )

#     if question_type == "non_striker":
#         return (
#             f"{context['current_non_striker']} is the current non-striker."
#             if context["current_non_striker"]
#             else "The non-striker is not available in the ball records."
#         )

#     if question_type == "current_bowler":
#         return (
#             f"{context['current_bowler']} is the latest recorded bowler."
#             if context["current_bowler"]
#             else "The current bowler is not available in the ball records."
#         )

#     if question_type == "score":
#         return (
#             f"{innings['batting_team'] or 'The batting team'} "
#             f"are on {innings['runs']}/{innings['wickets']} "
#             f"after {innings['overs']} overs."
#         )

#     if question_type == "wickets":
#         return f"{innings['wickets']} wickets have fallen."

#     if question_type == "run_rate":
#         return f"The current run rate is {innings['run_rate']} runs per over."

#     if question_type == "overs":
#         return (
#             f"{innings['overs']} overs have been completed "
#             f"({innings['legal_balls']} legal balls)."
#         )

#     if question_type == "top_scorer":
#         stats = context["batting_statistics"]

#         if not stats:
#             return "No batting records are available yet."

#         top = max(stats, key=lambda item: item["runs"])

#         return (
#             f"{top['player']} is the top scorer with "
#             f"{top['runs']} runs from {top['balls']} balls."
#         )

#     if question_type == "batting_stats":
#         return format_batting_statistics(context["batting_statistics"])

#     if question_type == "top_bowler":
#         stats = context["bowling_statistics"]

#         if not stats:
#             return "No bowling records are available yet."

#         top = max(stats, key=lambda item: item["wickets"])

#         return (
#             f"{top['player']} has taken {top['wickets']} wickets "
#             f"and conceded {top['runs_conceded']} recorded runs."
#         )

#     if question_type == "bowling_stats":
#         return (
#             format_bowling_statistics(context["bowling_statistics"])
#             + "\nNote: runs conceded are calculated from recorded total "
#               "delivery runs. Extra-type deductions are not available "
#               "in the current calculation."
#         )

#     if question_type == "fours":
#         return f"{context['fours']} fours have been recorded."

#     if question_type == "sixes":
#         return f"{context['sixes']} sixes have been recorded."

#     if question_type == "wicket_details":
#         wickets = context["wicket_details"]

#         if not wickets:
#             return "No wickets have been recorded in this innings."

#         lines = []

#         for wicket in wickets:
#             lines.append(
#                 f"{wicket['dismissed_player'] or 'Unknown batter'} "
#                 f"was dismissed at {wicket['over']}.{wicket['ball']}. "
#                 f"Bowler: {wicket['bowler'] or 'Unknown'}. "
#                 f"Dismissal: {wicket['wicket_type'] or 'Not recorded'}."
#             )

#         return "\n".join(lines)

#     if question_type == "last_ball":
#         deliveries = context["last_ball"]

#         if not deliveries:
#             return "No delivery has been recorded yet."

#         ball = deliveries[-1]

#         result = (
#             f"Latest recorded delivery: {ball['over']}.{ball['ball']}. "
#             f"{ball['striker']} faced {ball['bowler']}. "
#             f"Runs scored: {ball['total_runs']}."
#         )

#         if ball["is_wicket"]:
#             result += (
#                 f" Wicket: {ball['dismissed_player'] or 'Batter dismissed'}."
#             )

#         if ball["extra_type"]:
#             result += f" Extra: {ball['extra_type']}."

#         return result

#     if question_type == "recent":
#         deliveries = context["recent_deliveries"]

#         if not deliveries:
#             return "No recent deliveries are available."

#         lines = []

#         for ball in deliveries:
#             result = (
#                 f"{ball['over']}.{ball['ball']}: "
#                 f"{ball['total_runs']} runs"
#             )

#             if ball["is_wicket"]:
#                 result += (
#                     f", wicket of "
#                     f"{ball['dismissed_player'] or 'unknown batter'}"
#                 )

#             if ball["extra_type"]:
#                 result += f", {ball['extra_type']}"

#             lines.append(result)

#         return "Recent recorded deliveries:\n" + "\n".join(lines)

#     if question_type == "last_over":
#         deliveries = context["last_over_deliveries"]

#         if not deliveries:
#             return "No over records are available yet."

#         total_runs = sum(item["runs"] for item in deliveries)
#         total_wickets = sum(
#             1 for item in deliveries if item["is_wicket"]
#         )

#         over_number = deliveries[-1]["over"]

#         return (
#             f"Latest recorded over number {over_number}: "
#             f"{total_runs} runs and {total_wickets} wickets "
#             f"from {len(deliveries)} recorded deliveries."
#         )

#     if question_type == "match_situation":
#         if context["target"] is None:
#             return (
#                 f"{innings['batting_team'] or 'The batting team'} "
#                 f"are on {innings['runs']}/{innings['wickets']} "
#                 f"after {innings['overs']} overs. "
#                 "A target is not available from the recorded innings."
#             )

#         return (
#             f"{innings['batting_team']} need "
#             f"{context['runs_needed']} more runs to reach "
#             f"the target of {context['target']}. "
#             f"{context['balls_remaining']} balls remain, assuming "
#             f"a standard 20-over innings."
#         )

#     if question_type == "summary":
#         return (
#             f"{match['team_a']} vs {match['team_b']} at "
#             f"{match['venue'] or 'an unrecorded venue'}. "
#             f"Status: {match['status']}. "
#             f"Current innings: {innings['batting_team'] or 'Unknown'} "
#             f"{innings['runs']}/{innings['wickets']} "
#             f"({innings['overs']} overs). "
#             f"Run rate: {innings['run_rate']}."
#         )

#     return None


# # ---------------------------------------------------------
# # QUERY SUGGESTIONS AND STANDARD RESPONSES
# # ---------------------------------------------------------

# FALLBACK_MESSAGE = (
#     "Sorry, I couldn't understand your match-related question. "
#     "Please rephrase your query or try one of the example questions below."
# )

# EXAMPLE_QUESTIONS = [
#     "What is the current score?",
#     "Who is the top scorer?",
#     "How many wickets have fallen?",
#     "What happened in the last over?",
#     "Show batting statistics.",
#     "Show bowling statistics.",
# ]

# # Each entry represents a question that the current database answerer supports.
# # Add aliases when users commonly phrase the same question differently.
# SUPPORTED_QUERY_GROUPS = [
#     ("teams", "Which teams are playing?", ["who is playing", "which teams", "teams in this match"]),
#     ("venue", "Where is the match being played?", ["match venue", "which stadium", "where is the ground"]),
#     ("status", "What is the match status?", ["is the match live", "is the match completed"]),
#     ("batting_team", "Which team is batting?", ["who is batting", "current batting team"]),
#     ("bowling_team", "Which team is bowling?", ["who is bowling", "current bowling team"]),
#     ("striker", "Who is the batter on strike?", ["who is facing", "current striker", "who is batting now"]),
#     ("non_striker", "Who is the non-striker?", ["who is at the non striker end", "other batter"]),
#     ("current_bowler", "Who is bowling currently?", ["current bowler", "who is the bowler"]),
#     ("score", "What is the current score?", ["show the score", "score now", "how many runs"]),
#     ("wickets", "How many wickets have fallen?", ["wickets down", "how many wickets", "wickets lost"]),
#     ("run_rate", "What is the current run rate?", ["scoring rate", "run rate now"]),
#     ("overs", "How many overs have been bowled?", ["overs completed", "how many balls bowled", "current over"]),
#     ("top_scorer", "Who is the top scorer?", ["who scored the most runs", "highest run scorer", "best batter"]),
#     ("batting_stats", "Show batting statistics.", ["show batting scorecard", "all batsmen stats", "player batting performance"]),
#     ("top_bowler", "Who is the top bowler?", ["who took the most wickets", "best bowler"]),
#     ("bowling_stats", "Show bowling statistics.", ["show bowling scorecard", "bowler figures", "player bowling performance"]),
#     ("fours", "How many fours have been hit?", ["total fours", "four count"]),
#     ("sixes", "How many sixes have been hit?", ["total sixes", "six count"]),
#     ("wicket_details", "Show the fall of wickets.", ["who got out", "wicket details", "dismissed players"]),
#     ("last_ball", "What happened on the last ball?", ["last delivery", "previous ball", "latest ball"]),
#     ("recent", "Show the recent deliveries.", ["last six balls", "recent balls", "what happened recently"]),
#     ("last_over", "What happened in the last over?", ["latest over summary", "previous over"]),
#     ("match_situation", "What is the current match situation?", ["how many runs are needed", "what is the target", "can they win"]),
#     ("summary", "Give me a match summary.", ["match overview", "summarize the match", "tell me about the match"]),
# ]


# def _query_similarity(question: str, candidate: str) -> float:
#     """Return a 0..1 keyword-overlap score without rewarding generic words."""
#     stop_words = {
#         "a", "an", "the", "is", "are", "am", "was", "were", "be", "been",
#         "being", "what", "which", "who", "where", "when", "how", "many",
#         "me", "my", "please", "can", "you", "could", "would", "do", "does",
#         "did", "tell", "show", "give", "get", "i", "about", "of", "in", "on",
#         "for", "to", "from", "this", "that", "it", "now", "currently",
#     }

#     question_tokens = {
#         token for token in normalize_question(question).split()
#         if token not in stop_words and len(token) > 1
#     }
#     candidate_tokens = {
#         token for token in normalize_question(candidate).split()
#         if token not in stop_words and len(token) > 1
#     }
#     if not question_tokens or not candidate_tokens:
#         return 0.0

#     return len(question_tokens & candidate_tokens) / len(question_tokens)


# def find_matching_queries(question: str, threshold: float = 0.50, limit: int = 3):
#     """Return up to three distinct supported queries scoring at least threshold."""
#     ranked = []

#     for _question_type, label, aliases in SUPPORTED_QUERY_GROUPS:
#         score = max(
#             _query_similarity(question, candidate)
#             for candidate in [label, *aliases]
#         )
#         if score >= threshold:
#             ranked.append((score, label))

#     # Keep the strongest match first and avoid duplicate labels.
#     ranked.sort(key=lambda item: item[0], reverse=True)
#     suggestions = []
#     seen = set()
#     for score, label in ranked:
#         if label in seen:
#             continue
#         seen.add(label)
#         suggestions.append({"label": label, "query": label, "score": round(score, 2)})
#         if len(suggestions) == limit:
#             break

#     return suggestions


# def answer_response(message: str):
#     """Consistent response shape for a successfully answered question."""
#     return {"status": "answer", "message": message, "suggestions": []}


# def fallback_response(message: str = FALLBACK_MESSAGE):
#     """Consistent friendly fallback with examples the UI can render."""
#     return {
#         "status": "fallback",
#         "message": message,
#         "suggestions": [
#             {"label": item, "query": item}
#             for item in EXAMPLE_QUESTIONS
#         ],
#     }


# def suggestion_response(suggestions):
#     return {
#         "status": "suggestions",
#         "message": (
#             "I'm not completely sure what you're looking for. "
#             "Did you mean one of these questions?"
#         ),
#         "suggestions": suggestions,
#     }


# # ---------------------------------------------------------
# # ASK MATCH ENTRY POINT
# # ---------------------------------------------------------

# def ask_match_question(db: Session, match_id: str, question: str):
#     """Answer supported questions or return relevant suggestions/fallback.

#     Response contract:
#       {"status": "answer", "message": str, "suggestions": []}
#       {"status": "suggestions", "message": str, "suggestions": [...]}
#       {"status": "fallback", "message": str, "suggestions": [...]}

#     The API route and frontend should pass/render this object as JSON.
#     """
#     question = (question or "").strip()

#     if not question:
#         return fallback_response("Please enter a question about this match.")

#     try:
#         context = build_question_context(db, match_id, question)

#         if not context:
#             return fallback_response("I couldn't find this match. Please select a valid match and try again.")

#         # Supported questions continue to use reliable database calculations.
#         direct_answer = answer_from_match_data(question, context)
#         if direct_answer:
#             return answer_response(direct_answer)

#         # Unknown phrasing: offer the three closest supported questions only
#         # when at least one candidate reaches the 50% similarity threshold.
#         suggestions = find_matching_queries(question, threshold=0.50, limit=3)
#         if suggestions:
#             return suggestion_response(suggestions)

#         # No relevant match: do not send arbitrary prompts to the model.
#         return fallback_response()

#     except Exception:
#         logger.exception("Ask Match failed for match %s", match_id)
#         # Keep technical exceptions in server logs; show a friendly message to users.
#         return fallback_response(
#             "Sorry, I couldn't process that question right now. "
#             "Please rephrase it or try one of the example questions."
#         )






import logging
import re
from collections import defaultdict

from sqlalchemy.orm import Session

from app.models.ball import Ball
from app.models.innings import Innings
from app.models.match import Match

logger = logging.getLogger(__name__)


# ---------------------------------------------------------
# GENERAL HELPERS
# ---------------------------------------------------------

def normalize_question(question: str) -> str:
    question = (question or "").lower().strip()
    question = re.sub(r"[^a-z0-9\s-]", " ", question)
    question = re.sub(r"\s+", " ", question)
    return question


def format_overs(legal_balls: int) -> str:
    legal_balls = int(legal_balls or 0)
    return f"{legal_balls // 6}.{legal_balls % 6}"


def get_match_and_innings(db: Session, match_id: str):
    match = db.query(Match).filter(Match.id == match_id).first()

    if not match:
        return None, None

    innings = None

    if match.current_innings_id:
        innings = (
            db.query(Innings)
            .filter(Innings.id == match.current_innings_id)
            .first()
        )

    if not innings:
        innings = (
            db.query(Innings)
            .filter(Innings.match_id == match_id)
            .order_by(Innings.innings_number.desc())
            .first()
        )

    return match, innings


def get_innings_balls(db: Session, innings_id):
    if innings_id is None:
        return []

    return (
        db.query(Ball)
        .filter(Ball.innings_id == innings_id)
        .order_by(Ball.seq.asc())
        .all()
    )


# ---------------------------------------------------------
# BALL AND SCORECARD STATISTICS
# ---------------------------------------------------------

def get_batting_statistics(balls):
    statistics = defaultdict(lambda: {
        "runs": 0,
        "balls": 0,
        "fours": 0,
        "sixes": 0,
        "dismissed": False,
    })

    for ball in balls:
        batter = ball.striker

        if not batter:
            continue

        batter_runs = int(ball.batter_runs or 0)

        statistics[batter]["runs"] += batter_runs

        if ball.is_legal:
            statistics[batter]["balls"] += 1

        if batter_runs == 4:
            statistics[batter]["fours"] += 1
        elif batter_runs == 6:
            statistics[batter]["sixes"] += 1

        if ball.is_wicket and ball.dismissed_player:
            statistics[ball.dismissed_player]["dismissed"] = True

    result = []

    for player, data in statistics.items():
        runs = data["runs"]
        faced = data["balls"]

        result.append({
            "player": player,
            "runs": runs,
            "balls": faced,
            "fours": data["fours"],
            "sixes": data["sixes"],
            "strike_rate": round(runs * 100 / faced, 2) if faced else 0,
            "dismissed": data["dismissed"],
        })

    return sorted(result, key=lambda item: item["runs"], reverse=True)


def get_bowling_statistics(balls):
    statistics = defaultdict(lambda: {
        "runs_conceded": 0,
        "legal_balls": 0,
        "wickets": 0,
    })

    for ball in balls:
        bowler = ball.bowler

        if not bowler:
            continue

        statistics[bowler]["runs_conceded"] += int(ball.total_runs or 0)

        if ball.is_legal:
            statistics[bowler]["legal_balls"] += 1

        if ball.is_wicket:
            statistics[bowler]["wickets"] += 1

    result = []

    for player, data in statistics.items():
        legal_balls = data["legal_balls"]
        runs = data["runs_conceded"]

        result.append({
            "player": player,
            "runs_conceded": runs,
            "legal_balls": legal_balls,
            "overs": format_overs(legal_balls),
            "wickets": data["wickets"],
            "economy": round(runs * 6 / legal_balls, 2) if legal_balls else 0,
        })

    return sorted(
        result,
        key=lambda item: (item["wickets"], -item["economy"]),
        reverse=True,
    )


def get_wicket_details(balls):
    result = []

    for ball in balls:
        if ball.is_wicket:
            result.append({
                "over": ball.over_number,
                "ball": ball.ball_number,
                "dismissed_player": ball.dismissed_player,
                "bowler": ball.bowler,
                "wicket_type": ball.wicket_type,
            })

    return result


def get_recent_deliveries(balls, count=6):
    result = []

    for ball in balls[-count:]:
        result.append({
            "seq": ball.seq,
            "over": ball.over_number,
            "ball": ball.ball_number,
            "striker": ball.striker,
            "non_striker": ball.non_striker,
            "bowler": ball.bowler,
            "batter_runs": int(ball.batter_runs or 0),
            "extra_runs": int(ball.extra_runs or 0),
            "total_runs": int(ball.total_runs or 0),
            "extra_type": ball.extra_type,
            "is_legal": bool(ball.is_legal),
            "is_wicket": bool(ball.is_wicket),
            "wicket_type": ball.wicket_type,
            "dismissed_player": ball.dismissed_player,
        })

    return result


# ---------------------------------------------------------
# COMPLETE MATCH CONTEXT
# ---------------------------------------------------------

def build_question_context(db: Session, match_id: str, question=None):
    match, innings = get_match_and_innings(db, match_id)

    if not match:
        return None

    balls = get_innings_balls(db, innings.id) if innings else []

    if innings:
        runs = int(innings.total_runs or 0)
        wickets = int(innings.total_wickets or 0)
        legal_balls = int(innings.legal_balls or 0)

        batting_team = innings.batting_team
        bowling_team = innings.bowling_team
        innings_number = innings.innings_number
        innings_status = innings.status
    else:
        runs = int(match.total_runs or 0)
        wickets = int(match.total_wickets or 0)
        legal_balls = int(match.legal_balls or 0)

        batting_team = None
        bowling_team = None
        innings_number = None
        innings_status = None

    if innings and balls:
        if runs == 0:
            runs = sum(int(ball.total_runs or 0) for ball in balls)

        if wickets == 0:
            wickets = sum(1 for ball in balls if ball.is_wicket)

        if legal_balls == 0:
            legal_balls = sum(1 for ball in balls if ball.is_legal)

    run_rate = round(runs * 6 / legal_balls, 2) if legal_balls else 0

    previous_innings = []

    if innings:
        previous_innings = (
            db.query(Innings)
            .filter(
                Innings.match_id == match_id,
                Innings.innings_number < innings.innings_number,
            )
            .order_by(Innings.innings_number.asc())
            .all()
        )

    target = None

    if previous_innings:
        previous_total = sum(
            int(item.total_runs or 0)
            for item in previous_innings
        )
        target = previous_total + 1

    runs_needed = max(target - runs, 0) if target else None
    balls_remaining = max(120 - legal_balls, 0) if target else None

    batting_statistics = get_batting_statistics(balls)
    bowling_statistics = get_bowling_statistics(balls)
    wicket_details = get_wicket_details(balls)

    latest_ball = balls[-1] if balls else None

    latest_over = latest_ball.over_number if latest_ball else None

    last_over_balls = [
        ball for ball in balls
        if latest_over is not None and ball.over_number == latest_over
    ]

    return {
        "match": {
            "id": match.id,
            "team_a": match.team_a,
            "team_b": match.team_b,
            "team_a_short": match.team_a_short,
            "team_b_short": match.team_b_short,
            "venue": match.venue,
            "status": match.status,
        },
        "innings": {
            "number": innings_number,
            "status": innings_status,
            "batting_team": batting_team,
            "bowling_team": bowling_team,
            "runs": runs,
            "wickets": wickets,
            "legal_balls": legal_balls,
            "overs": format_overs(legal_balls),
            "run_rate": run_rate,
        },
        "target": target,
        "runs_needed": runs_needed,
        "balls_remaining": balls_remaining,
        "current_striker": latest_ball.striker if latest_ball else None,
        "current_non_striker": latest_ball.non_striker if latest_ball else None,
        "current_bowler": latest_ball.bowler if latest_ball else None,
        "last_ball": get_recent_deliveries(balls, 1),
        "recent_deliveries": get_recent_deliveries(balls, 6),
        "last_over_deliveries": [
            {
                "over": ball.over_number,
                "ball": ball.ball_number,
                "runs": int(ball.total_runs or 0),
                "is_wicket": bool(ball.is_wicket),
                "dismissed_player": ball.dismissed_player,
                "extra_type": ball.extra_type,
            }
            for ball in last_over_balls
        ],
        "batting_statistics": batting_statistics,
        "bowling_statistics": bowling_statistics,
        "wicket_details": wicket_details,
        "fours": sum(
            1 for ball in balls if int(ball.batter_runs or 0) == 4
        ),
        "sixes": sum(
            1 for ball in balls if int(ball.batter_runs or 0) == 6
        ),
    }


# ---------------------------------------------------------
# QUESTION CLASSIFICATION
# ---------------------------------------------------------

def identify_question_type(question: str):
    text = normalize_question(question)

    if any(x in text for x in (
        "which teams are playing", "which team is playing",
        "who is playing", "teams playing", "playing teams",
        "team a and team b",
    )):
        return "teams"

    if any(x in text for x in (
        "venue", "stadium", "ground", "where is the match",
        "where is it being played", "match location",
    )):
        return "venue"

    if any(x in text for x in (
        "match status", "is the match live", "is it live",
        "match state", "is match completed",
    )):
        return "status"

    if any(x in text for x in (
        "current batting team", "which team is batting",
        "which team is currently batting", "which side is currently batting",
        "who is batting", "who is currently batting", "currently batting",
        "batting team", "batting side", "team batting",
    )):
        return "batting_team"

    if any(x in text for x in (
        "current bowling team", "which team is bowling",
        "which team is currently bowling", "which side is bowling",
        "who is bowling", "bowling team", "bowling side", "team bowling",
    )):
        return "bowling_team"

    if any(x in text for x in (
        "non striker", "non-striker", "who is not on strike",
        "other batter", "other batsman",
    )):
        return "non_striker"

    if any(x in text for x in (
        "current striker", "who is on strike", "who is facing",
        "who is facing the ball", "batter on strike",
        "batsman on strike", "striker",
    )):
        return "striker"

    if any(x in text for x in (
        "current bowler", "who is the bowler", "who is bowling now",
        "who is bowling currently", "bowler now", "which bowler is bowling",
    )):
        return "current_bowler"

    if any(x in text for x in (
        "last ball", "previous ball", "last delivery",
        "previous delivery", "what happened in the last ball",
    )):
        return "last_ball"

    if any(x in text for x in (
        "last over", "previous over", "latest over",
        "what happened in the over",
    )):
        return "last_over"

    if any(x in text for x in (
        "last six balls", "last 6 balls", "recent balls",
        "recent deliveries", "recent overs", "what happened recently",
    )):
        return "recent"

    if any(x in text for x in (
        "top scorer", "highest scorer", "most runs",
        "who scored the most", "best batsman", "best batter",
        "leading run scorer",
    )):
        return "top_scorer"

    if any(x in text for x in (
        "batting statistics", "batting stats", "all batsmen",
        "all batters", "batter scorecard", "batting scorecard",
        "player runs",
    )):
        return "batting_stats"

    if any(x in text for x in (
        "top bowler", "best bowler", "most wickets",
        "highest wickets", "leading wicket taker", "wickets taken by",
    )):
        return "top_bowler"

    if any(x in text for x in (
        "bowling statistics", "bowling stats", "bowling figures",
        "bowling scorecard", "all bowlers",
    )):
        return "bowling_stats"

    if any(x in text for x in (
        "how many fours", "number of fours", "total fours",
        "four count", "fours hit",
    )):
        return "fours"

    if any(x in text for x in (
        "how many sixes", "number of sixes", "total sixes",
        "six count", "sixes hit",
    )):
        return "sixes"

    if any(x in text for x in (
        "who got out", "who was dismissed", "dismissed players",
        "fall of wickets", "wicket details", "wicket history",
    )):
        return "wicket_details"

    if any(x in text for x in (
        "how many wickets", "wickets fallen", "wickets lost",
        "total wickets", "wickets down",
    )):
        return "wickets"

    if any(x in text for x in (
        "run rate", "current run rate", "scoring rate", "runrate",
    )):
        return "run_rate"

    if any(x in text for x in (
        "how many overs", "overs completed", "current over",
        "overs bowled", "balls bowled", "how many balls",
    )):
        return "overs"

    if any(x in text for x in (
        "runs needed", "runs required", "how many runs to win",
        "target", "required run rate", "can they win", "match situation",
    )):
        return "match_situation"

    if any(x in text for x in (
        "current score", "what is the score", "what is the current score",
        "score now", "team score", "total score", "how many runs", "scorecard",
    )):
        return "score"

    if any(x in text for x in (
        "match summary", "summarize the match", "summary of the match",
        "tell me about the match", "match overview", "give me an overview",
    )):
        return "summary"

    return "general"


# ---------------------------------------------------------
# DIRECT ANSWERS FROM DATABASE
# ---------------------------------------------------------

def format_batting_statistics(statistics):
    if not statistics:
        return "No batting records are available yet."

    lines = []

    for item in statistics:
        lines.append(
            f"{item['player']}: {item['runs']} runs off "
            f"{item['balls']} balls, {item['fours']} fours, "
            f"{item['sixes']} sixes, strike rate {item['strike_rate']}."
        )

    return "\n".join(lines)


def format_bowling_statistics(statistics):
    if not statistics:
        return "No bowling records are available yet."

    lines = []

    for item in statistics:
        lines.append(
            f"{item['player']}: {item['wickets']} wickets, "
            f"{item['runs_conceded']} recorded runs conceded, "
            f"{item['overs']} overs, economy {item['economy']}."
        )

    return "\n".join(lines)


def answer_from_match_data(question: str, context: dict):
    question_type = identify_question_type(question)

    match = context["match"]
    innings = context["innings"]

    if question_type == "teams":
        return f"{match['team_a']} are playing {match['team_b']}."

    if question_type == "venue":
        return (
            f"The match is being played at {match['venue']}."
            if match["venue"]
            else "The match venue is not available in the records."
        )

    if question_type == "status":
        return f"The recorded match status is {match['status']}."

    if question_type == "batting_team":
        return (
            f"{innings['batting_team']} are currently batting."
            if innings["batting_team"]
            else "The current batting team is not available in the records."
        )

    if question_type == "bowling_team":
        return (
            f"{innings['bowling_team']} are currently bowling."
            if innings["bowling_team"]
            else "The current bowling team is not available in the records."
        )

    if question_type == "striker":
        return (
            f"{context['current_striker']} is currently on strike."
            if context["current_striker"]
            else "The current striker is not available in the ball records."
        )

    if question_type == "non_striker":
        return (
            f"{context['current_non_striker']} is the current non-striker."
            if context["current_non_striker"]
            else "The non-striker is not available in the ball records."
        )

    if question_type == "current_bowler":
        return (
            f"{context['current_bowler']} is the latest recorded bowler."
            if context["current_bowler"]
            else "The current bowler is not available in the ball records."
        )

    if question_type == "score":
        return (
            f"{innings['batting_team'] or 'The batting team'} "
            f"are on {innings['runs']}/{innings['wickets']} "
            f"after {innings['overs']} overs."
        )

    if question_type == "wickets":
        return f"{innings['wickets']} wickets have fallen."

    if question_type == "run_rate":
        return f"The current run rate is {innings['run_rate']} runs per over."

    if question_type == "overs":
        return (
            f"{innings['overs']} overs have been completed "
            f"({innings['legal_balls']} legal balls)."
        )

    if question_type == "top_scorer":
        stats = context["batting_statistics"]

        if not stats:
            return "No batting records are available yet."

        top = max(stats, key=lambda item: item["runs"])

        return (
            f"{top['player']} is the top scorer with "
            f"{top['runs']} runs from {top['balls']} balls."
        )

    if question_type == "batting_stats":
        return format_batting_statistics(context["batting_statistics"])

    if question_type == "top_bowler":
        stats = context["bowling_statistics"]

        if not stats:
            return "No bowling records are available yet."

        top = max(stats, key=lambda item: item["wickets"])

        return (
            f"{top['player']} has taken {top['wickets']} wickets "
            f"and conceded {top['runs_conceded']} recorded runs."
        )

    if question_type == "bowling_stats":
        return (
            format_bowling_statistics(context["bowling_statistics"])
            + "\nNote: runs conceded are calculated from recorded total "
            "delivery runs. Extra-type deductions are not available "
            "in the current calculation."
        )

    if question_type == "fours":
        return f"{context['fours']} fours have been recorded."

    if question_type == "sixes":
        return f"{context['sixes']} sixes have been recorded."

    if question_type == "wicket_details":
        wickets = context["wicket_details"]

        if not wickets:
            return "No wickets have been recorded in this innings."

        lines = []

        for wicket in wickets:
            lines.append(
                f"{wicket['dismissed_player'] or 'Unknown batter'} "
                f"was dismissed at {wicket['over']}.{wicket['ball']}. "
                f"Bowler: {wicket['bowler'] or 'Unknown'}. "
                f"Dismissal: {wicket['wicket_type'] or 'Not recorded'}."
            )

        return "\n".join(lines)

    if question_type == "last_ball":
        deliveries = context["last_ball"]

        if not deliveries:
            return "No delivery has been recorded yet."

        ball = deliveries[-1]

        result = (
            f"Latest recorded delivery: {ball['over']}.{ball['ball']}. "
            f"{ball['striker']} faced {ball['bowler']}. "
            f"Runs scored: {ball['total_runs']}."
        )

        if ball["is_wicket"]:
            result += (
                f" Wicket: {ball['dismissed_player'] or 'Batter dismissed'}."
            )

        if ball["extra_type"]:
            result += f" Extra: {ball['extra_type']}."

        return result

    if question_type == "recent":
        deliveries = context["recent_deliveries"]

        if not deliveries:
            return "No recent deliveries are available."

        lines = []

        for ball in deliveries:
            result = (
                f"{ball['over']}.{ball['ball']}: "
                f"{ball['total_runs']} runs"
            )

            if ball["is_wicket"]:
                result += (
                    f", wicket of "
                    f"{ball['dismissed_player'] or 'unknown batter'}"
                )

            if ball["extra_type"]:
                result += f", {ball['extra_type']}"

            lines.append(result)

        return "Recent recorded deliveries:\n" + "\n".join(lines)

    if question_type == "last_over":
        deliveries = context["last_over_deliveries"]

        if not deliveries:
            return "No over records are available yet."

        total_runs = sum(item["runs"] for item in deliveries)
        total_wickets = sum(1 for item in deliveries if item["is_wicket"])
        over_number = deliveries[-1]["over"]

        return (
            f"Latest recorded over number {over_number}: "
            f"{total_runs} runs and {total_wickets} wickets "
            f"from {len(deliveries)} recorded deliveries."
        )

    if question_type == "match_situation":
        if context["target"] is None:
            return (
                f"{innings['batting_team'] or 'The batting team'} "
                f"are on {innings['runs']}/{innings['wickets']} "
                f"after {innings['overs']} overs. "
                "A target is not available from the recorded innings."
            )

        return (
            f"{innings['batting_team']} need "
            f"{context['runs_needed']} more runs to reach "
            f"the target of {context['target']}. "
            f"{context['balls_remaining']} balls remain, assuming "
            "a standard 20-over innings."
        )

    if question_type == "summary":
        return (
            f"{match['team_a']} vs {match['team_b']} at "
            f"{match['venue'] or 'an unrecorded venue'}. "
            f"Status: {match['status']}. "
            f"Current innings: {innings['batting_team'] or 'Unknown'} "
            f"{innings['runs']}/{innings['wickets']} "
            f"({innings['overs']} overs). "
            f"Run rate: {innings['run_rate']}."
        )

    return None


# ---------------------------------------------------------
# QUERY SUGGESTIONS
# ---------------------------------------------------------

FALLBACK_MESSAGE = (
    "Sorry, I couldn't understand your match-related question. "
    "Please rephrase your query or try one of the example questions below."
)

EXAMPLE_QUESTIONS = [
    "What is the current score?",
    "Who is the top scorer?",
    "How many wickets have fallen?",
    "What happened in the last over?",
    "Show batting statistics.",
    "Show bowling statistics.",
]

SUPPORTED_QUERY_GROUPS = [
    ("teams", "Which teams are playing?", ["who is playing", "which teams", "teams in this match"]),
    ("venue", "Where is the match being played?", ["match venue", "which stadium", "where is the ground"]),
    ("status", "What is the match status?", ["is the match live", "is the match completed"]),
    ("batting_team", "Which team is batting?", ["who is batting", "current batting team"]),
    ("bowling_team", "Which team is bowling?", ["who is bowling", "current bowling team"]),
    ("striker", "Who is the batter on strike?", ["who is facing", "current striker", "who is batting now"]),
    ("non_striker", "Who is the non-striker?", ["who is at the non striker end", "other batter"]),
    ("current_bowler", "Who is bowling currently?", ["current bowler", "who is the bowler"]),
    ("score", "What is the current score?", ["show the score", "score now", "how many runs"]),
    ("wickets", "How many wickets have fallen?", ["wickets down", "how many wickets", "wickets lost"]),
    ("run_rate", "What is the current run rate?", ["scoring rate", "run rate now"]),
    ("overs", "How many overs have been bowled?", ["overs completed", "how many balls bowled", "current over"]),
    ("top_scorer", "Who is the top scorer?", ["who scored the most runs", "highest run scorer", "best batter"]),
    ("batting_stats", "Show batting statistics.", ["show batting scorecard", "all batsmen stats", "player batting performance"]),
    ("top_bowler", "Who is the top bowler?", ["who took the most wickets", "best bowler"]),
    ("bowling_stats", "Show bowling statistics.", ["show bowling scorecard", "bowler figures", "player bowling performance"]),
    ("fours", "How many fours have been hit?", ["total fours", "four count"]),
    ("sixes", "How many sixes have been hit?", ["total sixes", "six count"]),
    ("wicket_details", "Show the fall of wickets.", ["who got out", "wicket details", "dismissed players"]),
    ("last_ball", "What happened on the last ball?", ["last delivery", "previous ball", "latest ball"]),
    ("recent", "Show the recent deliveries.", ["last six balls", "recent balls", "what happened recently"]),
    ("last_over", "What happened in the last over?", ["latest over summary", "previous over"]),
    ("match_situation", "What is the current match situation?", ["how many runs are needed", "what is the target", "can they win"]),
    ("summary", "Give me a match summary.", ["match overview", "summarize the match", "tell me about the match"]),
]


def _query_similarity(question: str, candidate: str) -> float:
    stop_words = {
        "a", "an", "the", "is", "are", "am", "was", "were", "be", "been",
        "being", "what", "which", "who", "where", "when", "how", "many",
        "me", "my", "please", "can", "you", "could", "would", "do", "does",
        "did", "tell", "show", "give", "get", "i", "about", "of", "in", "on",
        "for", "to", "from", "this", "that", "it", "now", "currently",
    }

    question_tokens = {
        token for token in normalize_question(question).split()
        if token not in stop_words and len(token) > 1
    }

    candidate_tokens = {
        token for token in normalize_question(candidate).split()
        if token not in stop_words and len(token) > 1
    }

    if not question_tokens or not candidate_tokens:
        return 0.0

    return len(question_tokens & candidate_tokens) / len(question_tokens)


def find_matching_queries(question: str, threshold: float = 0.50, limit: int = 3):
    ranked = []

    for _question_type, label, aliases in SUPPORTED_QUERY_GROUPS:
        score = max(
            _query_similarity(question, candidate)
            for candidate in [label, *aliases]
        )

        if score >= threshold:
            ranked.append((score, label))

    ranked.sort(key=lambda item: item[0], reverse=True)

    suggestions = []
    seen = set()

    for score, label in ranked:
        if label in seen:
            continue

        seen.add(label)
        suggestions.append(label)

        if len(suggestions) == limit:
            break

    return suggestions


# ---------------------------------------------------------
# FRONTEND-COMPATIBLE TEXT RESPONSES
# ---------------------------------------------------------

def format_suggestions_response(suggestions):
    lines = [
        "I'm not completely sure what you're looking for.",
        "Did you mean one of these questions?",
        "",
    ]

    for index, suggestion in enumerate(suggestions, start=1):
        lines.append(f"{index}. {suggestion}")

    lines.extend([
        "",
        "You can select one of these questions or rephrase your query.",
    ])

    return "\n".join(lines)


def format_fallback_response(message=FALLBACK_MESSAGE):
    lines = [
        message,
        "",
        "Here are some questions you can ask:",
        "",
    ]

    for index, question in enumerate(EXAMPLE_QUESTIONS, start=1):
        lines.append(f"{index}. {question}")

    return "\n".join(lines)


# ---------------------------------------------------------
# ASK MATCH ENTRY POINT
# ---------------------------------------------------------

def ask_match_question(db: Session, match_id: str, question: str) -> str:
    """
    Returns a plain string for backward compatibility with the
    existing API response model and frontend.

    No structured JSON response is returned from this function.
    """

    question = (question or "").strip()

    if not question:
        return "Please enter a question about this match."

    try:
        context = build_question_context(db, match_id, question)

        if not context:
            return (
                "I couldn't find this match. "
                "Please select a valid match and try again."
            )

        # First: answer supported questions directly from the database.
        direct_answer = answer_from_match_data(question, context)

        if direct_answer:
            return direct_answer

        # Second: find the three closest supported questions.
        suggestions = find_matching_queries(
            question,
            threshold=0.50,
            limit=3,
        )

        if suggestions:
            return format_suggestions_response(suggestions)

        # Third: generic fallback with example questions.
        return format_fallback_response()

    except Exception:
        logger.exception(
            "Ask Match failed for match %s",
            match_id,
        )

        return format_fallback_response(
            "Sorry, I couldn't process that question right now. "
            "Please rephrase it or try one of the example questions."
        )

