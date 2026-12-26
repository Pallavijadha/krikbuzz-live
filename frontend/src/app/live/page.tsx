
"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useRouter } from "next/navigation";
import { getToken, getUser, logout, authenticatedFetch } from "@/lib/auth";
import styles from "../page.module.css";
import PredictionPanel from "./PredictionPanel";
import ChatPanel, { type ChatMessage } from "./ChatPanel";

const MATCH_ID = "demo";
const API_URL = (
    process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001"
).replace(/\/$/, "");

const WS_URL = API_URL.replace(/^https:/, "wss:").replace(/^http:/, "ws:");

type Innings = {
    id: number;
    innings_number: number;
    batting_team: string;
    bowling_team: string;
    prediction_target_over: number | null;
    total_runs: number;
    total_wickets: number;
    legal_balls: number;
    overs: string;
    run_rate: number;
    status: string;
};

type Match = {
    id: string;
    team_a: string;
    team_b: string;
    team_a_short: string;
    team_b_short: string;
    venue: string | null;
    status: string;
    total_runs: number;
    total_wickets: number;
    legal_balls: number;
    overs: string;
    run_rate: number;
    current_innings: Innings | null;
};

type Ball = {
    id?: number;
    match_id: string;
    innings_id: number;
    seq: number;
    over_number: number;
    ball_number: number;
    striker: string | null;
    non_striker: string | null;
    bowler: string | null;
    batter_runs: number;
    extra_runs: number;
    total_runs: number;
    extra_type: string | null;
    is_legal: boolean;
    is_wicket: boolean;
    wicket_type: string | null;
    dismissed_player: string | null;
};

type Commentary = {
    id: number;
    match_id: string;
    ball_id: number;
    seq: number;
    innings_number: number;
    over_number: number;
    ball_number: number;
    commentary_text: string;
    ai_provider: string;
    created_at: string;
};
function deliveryLabel(ball: Ball) {
    if (ball.is_wicket) return "W";
    if (ball.extra_type === "wide") return `${ball.total_runs}wd`;
    if (ball.extra_type === "no_ball") return `${ball.total_runs}nb`;
    if (ball.extra_type === "bye") return `${ball.total_runs}b`;
    if (ball.extra_type === "leg_bye") return `${ball.total_runs}lb`;
    return String(ball.total_runs);
}

function deliveryClass(ball: Ball) {
    if (ball.is_wicket) return styles.wicket;
    if (ball.total_runs === 4) return styles.four;
    if (ball.total_runs === 6) return styles.six;
    if (ball.total_runs > 0) return styles.runs;
    return styles.dot;
}

export default function Home() {
    const router = useRouter();

    const handleLogout = () => {
        logout();
        router.replace("/login");
    };

    const [authChecking, setAuthChecking] = useState(true);

    const [match, setMatch] = useState<Match | null>(null);
    const [balls, setBalls] = useState<Ball[]>([]);
    const [liveChatMessages, setLiveChatMessages] = useState<ChatMessage[]>([]);
    const [commentaries, setCommentaries] = useState<Commentary[]>([]);
    const [connection, setConnection] = useState<
        "connecting" | "live" | "offline"
    >("connecting");
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");

    const lastSeq = useRef(0);
    const refreshInFlight = useRef(false);
    const refreshQueued = useRef(false);
    const mounted = useRef(false);

    // Verify that the user is logged in as a fan.
    useEffect(() => {
        const token = getToken();
        const user = getUser();

        if (!token || !user) {
            router.replace("/login");
            return;
        }

        if (user.role === "admin") {
            router.replace("/admin");
            return;
        }

        if (user.role !== "fan") {
            router.replace("/login");
            return;
        }

        setAuthChecking(false);
    }, [router]);

    // Load previously generated AI commentary.
    useEffect(() => {
        if (authChecking) return;

        let cancelled = false;

        const loadCommentary = async () => {
            try {
                const response = await authenticatedFetch(
                    `/api/matches/${MATCH_ID}/commentary?limit=40`
                );

                if (!response.ok) {
                    throw new Error(
                        `Commentary history returned ${response.status}`
                    );
                }

                const data: Commentary[] = await response.json();

                if (!cancelled && Array.isArray(data)) {
                    setCommentaries((previous) => {
                        const merged = new Map(
                            previous.map((item) => [item.id, item])
                        );

                        data.forEach((item) => merged.set(item.id, item));

                        return Array.from(merged.values())
                            .sort((a, b) => a.seq - b.seq)
                            .slice(-40);
                    });
                }
            } catch (error) {
                console.error("Unable to load AI commentary:", error);
            }
        };

        void loadCommentary();

        return () => {
            cancelled = true;
        };
    }, [authChecking]);
    // Prevent simultaneous REST requests.
    // const refreshMatch = useCallback(async () => {
    //     if (!mounted.current) return;

    //     if (refreshInFlight.current) {
    //         refreshQueued.current = true;
    //         return;
    //     }

    //     refreshInFlight.current = true;

    //     try {
    //         const [matchResponse, ballsResponse] = await Promise.all([
    //             fetch(`${API_URL}/api/matches/${MATCH_ID}`, {
    //                 cache: "no-store",
    //             }),
    //             fetch(
    //                 `${API_URL}/api/matches/${MATCH_ID}/balls?since=${lastSeq.current}`,
    //                 { cache: "no-store" }
    //             ),
    //         ]);

    //         if (!matchResponse.ok) {
    //             throw new Error(`Match API returned ${matchResponse.status}`);
    //         }

    //         if (!ballsResponse.ok) {
    //             throw new Error(`Ball feed API returned ${ballsResponse.status}`);
    //         }

    //         const matchData: Match = await matchResponse.json();
    //         const ballsData = await ballsResponse.json();

    //         const incoming: Ball[] = Array.isArray(ballsData)
    //             ? ballsData
    //             : ballsData.balls || [];

    //         if (!mounted.current) return;

    //         setMatch(matchData);

    //         if (incoming.length > 0) {
    //             const validBalls = incoming.filter(
    //                 (ball) =>
    //                     Number.isInteger(ball.seq) && ball.seq > 0
    //             );

    //             if (validBalls.length > 0) {
    //                 setBalls((previous) => {
    //                     const merged = new Map(
    //                         previous.map((ball) => [ball.seq, ball])
    //                     );

    //                     validBalls.forEach((ball) => {
    //                         merged.set(ball.seq, ball);
    //                     });

    //                     return Array.from(merged.values())
    //                         .sort((a, b) => a.seq - b.seq)
    //                         .slice(-40);
    //                 });

    //                 lastSeq.current = Math.max(
    //                     lastSeq.current,
    //                     ...validBalls.map((ball) => ball.seq)
    //                 );
    //             }
    //         }

    //         setError("");
    //     } catch (err) {
    //         if (mounted.current) {
    //             setError(
    //                 err instanceof Error
    //                     ? err.message
    //                     : "Unable to load match data."
    //             );
    //         }
    //     } finally {
    //         refreshInFlight.current = false;

    //         if (mounted.current) {
    //             setLoading(false);
    //         }

    //         // Run at most one additional refresh for queued events.
    //         if (refreshQueued.current) {
    //             refreshQueued.current = false;

    //             if (mounted.current) {
    //                 queueMicrotask(() => {
    //                     void refreshMatch();
    //                 });
    //             }
    //         }
    //     }
    // }, []);

const refreshMatch = useCallback(async () => {
    if (!mounted.current) return;

    if (refreshInFlight.current) {
        refreshQueued.current = true;
        return;
    }

    refreshInFlight.current = true;

    try {
        const matchResponse = await fetch(
            `${API_URL}/api/matches/${MATCH_ID}`,
            { cache: "no-store" }
        );

        if (!matchResponse.ok) {
            throw new Error(`Match API returned ${matchResponse.status}`);
        }

        const matchData: Match = await matchResponse.json();

        // Recover every missed ball in batches.
        const incoming: Ball[] = [];
        let cursor = lastSeq.current;
        const batchSize = 500;

        while (true) {
            const ballsResponse = await fetch(
                `${API_URL}/api/matches/${MATCH_ID}/balls?since=${cursor}&limit=${batchSize}`,
                { cache: "no-store" }
            );

            if (!ballsResponse.ok) {
                throw new Error(
                    `Ball feed API returned ${ballsResponse.status}`
                );
            }

            const ballsData = await ballsResponse.json();

            const page: Ball[] = Array.isArray(ballsData)
                ? ballsData
                : ballsData.balls || [];

            const validPage = page
                .filter(
                    (ball) =>
                        Number.isInteger(ball.seq) &&
                        ball.seq > cursor
                )
                .sort((a, b) => a.seq - b.seq);

            // Stop if the server returned no new sequence numbers.
            if (validPage.length === 0) break;

            incoming.push(...validPage);

            cursor = validPage[validPage.length - 1].seq;

            if (page.length < batchSize) break;
        }

        if (!mounted.current) return;

        setMatch(matchData);

        if (incoming.length > 0) {
            setBalls((previous) => {
                const merged = new Map(
                    previous.map((ball) => [ball.seq, ball])
                );

                incoming.forEach((ball) => {
                    merged.set(ball.seq, ball);
                });

                return Array.from(merged.values())
                    .sort((a, b) => a.seq - b.seq)
                    .slice(-40);
            });

            lastSeq.current = Math.max(
                lastSeq.current,
                ...incoming.map((ball) => ball.seq)
            );
        }

        setError("");
    } catch (err) {
        if (mounted.current) {
            setError(
                err instanceof Error
                    ? err.message
                    : "Unable to load match data."
            );
        }
    } finally {
        refreshInFlight.current = false;

        if (mounted.current) {
            setLoading(false);
        }

        if (refreshQueued.current) {
            refreshQueued.current = false;

            if (mounted.current) {
                queueMicrotask(() => {
                    void refreshMatch();
                });
            }
        }
    }
}, []);


    // Start live feed only after authentication succeeds.
    useEffect(() => {
        if (authChecking) return;

        mounted.current = true;

        let socket: WebSocket | null = null;
        let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
        let refreshTimer: ReturnType<typeof setTimeout> | null = null;
        let stopped = false;

        const connect = () => {
            if (stopped) return;

            if (
                socket &&
                (socket.readyState === WebSocket.CONNECTING ||
                    socket.readyState === WebSocket.OPEN)
            ) {
                return;
            }

            setConnection("connecting");

            const currentSocket = new WebSocket(
                `${WS_URL}/ws?matchId=${MATCH_ID}&since=${lastSeq.current}`
            );

            socket = currentSocket;

            currentSocket.onopen = () => {
                if (!stopped) {
                    setConnection("live");
                }
            };

            currentSocket.onmessage = (event) => {
                if (stopped) return;

                try {
                    const message = JSON.parse(event.data);

                    if (
                        message.type === "ball" &&
                        Number.isInteger(message.seq) &&
                        message.seq > lastSeq.current
                    ) {
                        // Coalesce multiple incoming events into one REST refresh.
                        if (refreshTimer) {
                            clearTimeout(refreshTimer);
                        }

                        refreshTimer = setTimeout(() => {
                            refreshTimer = null;

                            if (!stopped) {
                                void refreshMatch();
                            }
                        }, 250);
                    } else if (
                        message.type === "commentary" &&
                        message.match_id === MATCH_ID &&
                        Number.isInteger(message.id) &&
                        Number.isInteger(message.ball_id) &&
                        Number.isInteger(message.seq) &&
                        Number.isInteger(message.innings_number) &&
                        Number.isInteger(message.over_number) &&
                        Number.isInteger(message.ball_number) &&
                        typeof message.commentary_text === "string" &&
                        typeof message.created_at === "string"
                    ) {
                        const commentary: Commentary = {
                            id: message.id,
                            match_id: message.match_id,
                            ball_id: message.ball_id,
                            seq: message.seq,
                            innings_number: message.innings_number,
                            over_number: message.over_number,
                            ball_number: message.ball_number,
                            commentary_text: message.commentary_text,
                            ai_provider:
                                typeof message.ai_provider === "string"
                                    ? message.ai_provider
                                    : "AI",
                            created_at: message.created_at,
                        };

                        setCommentaries((previous) => {
                            const merged = new Map(
                                previous.map((item) => [item.id, item])
                            );

                            merged.set(commentary.id, commentary);

                            return Array.from(merged.values())
                                .sort((a, b) => a.seq - b.seq)
                                .slice(-40);
                        });
                    } else if (
                        message.type === "chat" &&
                        message.match_id === MATCH_ID &&
                        Number.isInteger(message.id) &&
                        Number.isInteger(message.user_id) &&
                        typeof message.text === "string" &&
                        typeof message.created_at === "string"
                    ) {
                        const chatMessage: ChatMessage = {
                            id: message.id,
                            user_id: message.user_id,
                            match_id: message.match_id,
                            text: message.text,
                            created_at: message.created_at,
                            user_name:
                                typeof message.user_name === "string"
                                    ? message.user_name
                                    : undefined,
                        };

                        setLiveChatMessages((previous) => {
                            const withoutDuplicate = previous.filter(
                                (item) => item.id !== chatMessage.id
                            );

                            return [...withoutDuplicate, chatMessage].slice(-100);
                        });
                    }
                } catch {
                    // Ignore malformed WebSocket messages.
                }
            };

            currentSocket.onerror = () => {
                if (!stopped) {
                    setConnection("offline");
                }
            };

            currentSocket.onclose = () => {
                if (socket === currentSocket) {
                    socket = null;
                }

                if (!stopped) {
                    setConnection("offline");

                    if (!reconnectTimer) {
                        reconnectTimer = setTimeout(() => {
                            reconnectTimer = null;
                            connect();
                        }, 3000);
                    }
                }
            };
        };

        const start = async () => {
            await refreshMatch();

            if (!stopped) {
                connect();
            }
        };

        void start();

        return () => {
            stopped = true;
            mounted.current = false;
            refreshQueued.current = false;

            if (reconnectTimer) {
                clearTimeout(reconnectTimer);
            }

            if (refreshTimer) {
                clearTimeout(refreshTimer);
            }

            socket?.close();
            socket = null;
        };
    }, [refreshMatch, authChecking]);

    const innings = match?.current_innings;

    const battingTeam =
        innings?.batting_team || match?.team_a || "India";

    const bowlingTeam =
        innings?.bowling_team || match?.team_b || "Australia";

    const score = innings
        ? `${innings.total_runs}/${innings.total_wickets}`
        : `${match?.total_runs ?? 0}/${match?.total_wickets ?? 0}`;

    const overs = innings?.overs || match?.overs || "0.0";
    const runRate = innings?.run_rate ?? match?.run_rate ?? 0;

    // Do not render dashboard while checking authentication.
    if (authChecking) {
        return (
            <main className="flex min-h-screen items-center justify-center bg-[#07111f] text-white">
                Verifying your account...
            </main>
        );
    }

    return (
        <main className={styles.page}>
            <header className={styles.header}>
                <a className={styles.brand} href="#">
                    <span className={styles.brandIcon}>K</span>
                    <span>
                        KRiK<span className={styles.brandAccent}>BUZZ</span>
                    </span>
                    <span className={styles.brandLive}>LIVE</span>
                </a>

                <nav className={styles.nav}>
                    <a className={styles.navActive} href="#live">
                        Live Match
                    </a>
                    <a href="#commentary">Commentary</a>
                    <a href="#chat">Chat</a>
                    <a href="#match-info">Match Info</a>
                </nav>

                <div className={styles.connection}>
                    <span
                        className={`${styles.connectionDot} ${connection === "live" ? styles.online : ""
                            }`}
                    />
                    {connection === "live"
                        ? "LIVE UPDATES"
                        : connection === "connecting"
                            ? "CONNECTING"
                            : "RECONNECTING"}
                </div>
                <button
                    type="button"
                    onClick={handleLogout}
                    style={{
                        backgroundColor: "#dc2626",
                        color: "#ffffff",
                        border: "none",
                        borderRadius: "6px",
                        padding: "10px 18px",
                        fontWeight: 600,
                        cursor: "pointer",
                        marginLeft: "16px",
                    }}
                >
                    Logout
                </button>
            </header>

            <section className={styles.hero} id="live">
                <div className={styles.heroTop}>
                    <div>
                        <div className={styles.eyebrow}>
                            INTERNATIONAL CRICKET
                        </div>
                        <h1>Match Centre</h1>
                        <p className={styles.subtitle}>
                            Live scores. Real-time action. AI-powered insights.
                        </p>
                    </div>

                    <div className={styles.livePill}>
                        <span />
                        {match?.status?.toUpperCase() || "MATCH CENTRE"}
                    </div>
                </div>

                <div className={styles.scoreCard}>
                    <div className={styles.matchMeta}>
                        <span>DEMO MATCH</span>
                        <span className={styles.metaDivider}>/</span>
                        <span>
                            {match?.venue || "International Cricket"}
                        </span>
                    </div>

                    <div className={styles.scoreLayout}>
                        <div className={styles.team}>
                            <div className={`${styles.flag} ${styles.indiaFlag}`}>
                                🇮🇳
                            </div>

                            <div>
                                <div className={styles.teamName}>
                                    {match?.team_a || "India"}
                                </div>
                                <div className={styles.teamShort}>
                                    {match?.team_a_short || "IND"}
                                </div>
                            </div>
                        </div>

                        <div className={styles.score}>
                            <div className={styles.scoreValue}>
                                {loading ? "â€”" : score}
                            </div>

                            <div className={styles.scoreOvers}>
                                ({overs} Overs)
                            </div>

                            <div className={styles.scoreStatus}>
                                <span className={styles.statusDot} />
                                {innings?.status || match?.status || "Loading"}
                            </div>
                        </div>

                        <div className={`${styles.team} ${styles.teamRight}`}>
                            <div className={styles.flag}>🇦🇺</div>

                            <div>
                                <div className={styles.teamName}>
                                    {match?.team_b || "Australia"}
                                </div>
                                <div className={styles.teamShort}>
                                    {match?.team_b_short || "AUS"}
                                </div>
                            </div>
                        </div>
                    </div>

                    <div className={styles.scoreDivider} />

                    <div className={styles.stats}>
                        <div className={styles.stat}>
                            <span className={styles.statLabel}>
                                CURRENT RUN RATE
                            </span>
                            <strong>{Number(runRate).toFixed(2)}</strong>
                        </div>

                        <div className={styles.stat}>
                            <span className={styles.statLabel}>
                                LEGAL BALLS
                            </span>
                            <strong>
                                {innings?.legal_balls ?? match?.legal_balls ?? 0}
                            </strong>
                        </div>

                        <div className={styles.stat}>
                            <span className={styles.statLabel}>INNINGS</span>
                            <strong>{innings?.innings_number ?? "â€”"}</strong>
                        </div>

                        <div className={styles.stat}>
                            <span className={styles.statLabel}>LAST BALL</span>
                            <strong>
                                {balls.length
                                    ? deliveryLabel(balls[balls.length - 1])
                                    : "â€”"}
                            </strong>
                        </div>
                    </div>
                </div>
            </section>

            {error && (
                <div className={styles.errorBanner}>
                    <strong>Connection issue:</strong> {error}
                    <button onClick={() => void refreshMatch()}>
                        Retry
                    </button>
                </div>
            )}

            <section className={styles.contentGrid}>
                <div className={styles.mainColumn}>
                    {innings && (
                        <PredictionPanel
                            key={`${innings.id}:${innings.prediction_target_over}`}
                            matchId={MATCH_ID}
                            inningsNumber={innings.innings_number}
                            legalBalls={innings.legal_balls}
                            inningsStatus={innings.status}
                            targetOver={innings.prediction_target_over}
                            refreshMatch={refreshMatch}
                        />
                    )}
                    <section className={styles.panel} id="commentary">
                        <div className={styles.panelHeader}>
                            <div>
                                <div className={styles.sectionEyebrow}>
                                    BALL BY BALL
                                </div>
                                <h2>Live Commentary</h2>
                            </div>

                            <span className={styles.liveTag}>
                                <span /> LIVE
                            </span>
                        </div>

                        <div className={styles.currentOver}>
                            <div className={styles.overHeading}>
                                <span>RECENT DELIVERIES</span>
                                <span>{balls.length} balls loaded</span>
                            </div>

                            <div className={styles.ballList}>
                                {balls.length === 0 ? (
                                    <p className={styles.emptyState}>
                                        {loading
                                            ? "Loading live deliveries..."
                                            : "Waiting for the first delivery..."}
                                    </p>
                                ) : (
                                    [...balls]
                                        .reverse()
                                        .slice(0, 18)
                                        .map((ball) => (
                                            <div
                                                className={styles.ballItem}
                                                key={ball.seq}
                                            >
                                                <span className={styles.ballOver}>
                                                    {ball.over_number}.{ball.ball_number}
                                                </span>

                                                <span
                                                    className={`${styles.ballResult} ${deliveryClass(
                                                        ball
                                                    )}`}
                                                >
                                                    {deliveryLabel(ball)}
                                                </span>

                                                <div className={styles.ballDetails}>
                                                    <strong>
                                                        {ball.is_wicket
                                                            ? `${ball.dismissed_player || "Wicket"
                                                            } dismissed`
                                                            : ball.total_runs === 0
                                                                ? "Dot ball"
                                                                : `${ball.total_runs} run${ball.total_runs === 1 ? "" : "s"
                                                                }`}
                                                    </strong>

                                                    <span>
                                                        {ball.bowler || "Bowler"} to{" "}
                                                        {ball.striker || "Batter"}
                                                        {ball.extra_type
                                                            ? ` Â· ${ball.extra_type.replace("_", " ")}`
                                                            : ""}
                                                        {ball.wicket_type
                                                            ? ` Â· ${ball.wicket_type}`
                                                            : ""}
                                                    </span>
                                                </div>

                                                <span className={styles.sequence}>
                                                    #{ball.seq}
                                                </span>
                                            </div>
                                        ))
                                )}
                            </div>
                        </div>
                    </section>

                    <section className={styles.panel} id="match-info">
                        <div className={styles.panelHeader}>
                            <div>
                                <div className={styles.sectionEyebrow}>
                                    MATCH DETAILS
                                </div>
                                <h2>Match Information</h2>
                            </div>
                        </div>

                        <div className={styles.infoGrid}>
                            <div>
                                <span>Match</span>
                                <strong>
                                    {match?.team_a || "India"} vs{" "}
                                    {match?.team_b || "Australia"}
                                </strong>
                            </div>

                            <div>
                                <span>Batting</span>
                                <strong>{battingTeam}</strong>
                            </div>

                            <div>
                                <span>Bowling</span>
                                <strong>{bowlingTeam}</strong>
                            </div>

                            <div>
                                <span>Match ID</span>
                                <strong>{MATCH_ID}</strong>
                            </div>
                        </div>
                    </section>
                </div>

                <aside className={styles.sideColumn}>
                    <ChatPanel
                        matchId={MATCH_ID}
                        liveMessages={liveChatMessages}
                    />

                    <section className={styles.panel}>
                        <div className={styles.panelHeader}>
                            <div>
                                <div className={styles.sectionEyebrow}>
                                    MATCH SNAPSHOT
                                </div>
                                <h2>At a Glance</h2>
                            </div>

                            <span className={styles.sparkle}>âœ¦</span>
                        </div>

                        <div className={styles.snapshotScore}>
                            <span>{battingTeam}</span>
                            <strong>{score}</strong>
                            <small>{overs} overs</small>
                        </div>

                        <div className={styles.snapshotRow}>
                            <span>Run rate</span>
                            <strong>{Number(runRate).toFixed(2)}</strong>
                        </div>

                        <div className={styles.snapshotRow}>
                            <span>Wickets fallen</span>
                            <strong>
                                {innings?.total_wickets ??
                                    match?.total_wickets ??
                                    0}
                            </strong>
                        </div>

                        <div className={styles.snapshotRow}>
                            <span>Legal deliveries</span>
                            <strong>
                                {innings?.legal_balls ??
                                    match?.legal_balls ??
                                    0}
                            </strong>
                        </div>
                    </section>

                                        <section
                        className={`${styles.panel} ${styles.aiPanel}`}
                    >
                        <div className={styles.aiIcon}>AI</div>

                        <div className={styles.sectionEyebrow}>
                            GROQ AI COMMENTARY
                        </div>

                        <div className={styles.aiHeading}>
                            <h2>Match Intelligence</h2>
                            <span className={styles.aiLiveTag}>
                                LIVE
                            </span>
                        </div>

                        <p>
                            Ball-by-ball commentary generated from actual
                            match events.
                        </p>

                        <div className={styles.commentaryList}>
                            {commentaries.length === 0 ? (
                                <div className={styles.emptyState}>
                                    Waiting for AI commentary...
                                </div>
                            ) : (
                                [...commentaries].reverse().map((item) => (
                                    <article
                                        key={item.id}
                                        className={styles.commentaryItem}
                                    >
                                        <div className={styles.commentaryMeta}>
                                            <span>
                                                Innings {item.innings_number}
                                            </span>
                                            <span>
                                                Over {item.over_number}.{item.ball_number}
                                            </span>
                                        </div>

                                        <p className={styles.commentaryText}>
                                            {item.commentary_text}
                                        </p>
                                    </article>
                                ))
                            )}
                        </div>

                        <div className={styles.aiComingSoon}>
                            AI-POWERED MATCH COVERAGE
                        </div>
                    </section>

                    <section className={styles.panel}>
                        <div className={styles.panelHeader}>
                            <div>
                                <div className={styles.sectionEyebrow}>
                                    LIVE CONNECTION
                                </div>
                                <h2>Feed Status</h2>
                            </div>
                        </div>

                        <div className={styles.feedStatus}>
                            <span
                                className={`${styles.connectionDot} ${connection === "live" ? styles.online : ""
                                    }`}
                            />

                            <div>
                                <strong>
                                    {connection === "live"
                                        ? "Connected"
                                        : connection === "connecting"
                                            ? "Connecting..."
                                            : "Reconnecting..."}
                                </strong>

                                <small>WebSocket Â· Match {MATCH_ID}</small>
                            </div>
                        </div>

                        <div className={styles.snapshotRow}>
                            <span>Last sequence</span>
                            <strong>{lastSeq.current}</strong>
                        </div>
                    </section>
                </aside>
            </section>

            <footer className={styles.footer}>
                <span className={styles.footerBrand}>
                    KRiK<span>BUZZ</span> LIVE
                </span>

                <span>
                    Real-time cricket, powered by intelligence.
                </span>
            </footer>
        </main>
    );
}



