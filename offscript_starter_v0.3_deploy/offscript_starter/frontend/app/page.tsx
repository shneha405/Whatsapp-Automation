const items = [
  ["Enquiries", "WhatsApp conversations and lead status"],
  ["Bookings", "Reservations, payment status and guest details"],
  ["Properties", "Inventory synchronised from channel manager"],
  ["Calendar", "Availability and occupancy overview"],
  ["Team", "Assignments for your 2–3 staff members"],
  ["Reports", "Revenue, occupancy and conversion summaries"]
];

export default function Home() {
  return <main style={{maxWidth:1100, margin:"40px auto", padding:24}}>
    <h1>OFFSCRIPT</h1>
    <p>Rental operations · WhatsApp-first booking management</p>
    <section style={{display:"grid",gridTemplateColumns:"repeat(auto-fit,minmax(220px,1fr))",gap:16}}>
      {items.map(([title,desc]) => <article key={title} style={{background:"white",padding:22,borderRadius:12,border:"1px solid #e5e7eb"}}>
        <h2>{title}</h2><p>{desc}</p><small>Integration pending configuration</small>
      </article>)}
    </section>
  </main>;
}
